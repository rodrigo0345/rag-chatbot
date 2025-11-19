import os
import traceback
import statistics
import uuid
import datetime
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from pymongo.synchronous.client_session import ClientSession
from typing import List, Dict, Any, Optional


class DatabaseRepository:
    def __init__(self):
        self._db = None
        self._client = None
        self.mongo_uri = os.getenv("MONGO_URI")
        self.mongo_db = os.getenv("MONGO_DB")

    @property
    def client(self):
        if self._client is None:
            self._client = MongoClient(self.mongo_uri)
        return self._client

    @property
    def db(self):
        if self._db is None:
            self._db = self.client[self.mongo_db]
            if 'chats' not in self._db.list_collection_names():
                self._db.create_collection('chats')
        return self._db

    def get_all_sessions(self) -> List[Dict[str, Any]]:
        """
        Retrieves all chat sessions, excluding the messages for brevity.

        :return: A list of session documents (without the 'messages' field).
        """
        try:
            # Use projection to exclude the (potentially large) messages array
            sessions = list(self.db.chats.find({}, projection={"messages": 0}))
            return sessions
        except PyMongoError as e:
            print(f"Failed to retrieve all sessions: {e}")
            traceback.print_exc()
            raise

    def get_messages_for_session(self, session_id: str) -> List[Dict[str, Any]]:
        """
        Gets all messages from a single specified session.

        :param session_id: The ID of the session to retrieve messages from.
        :return: A list of message dictionaries.
        """
        try:
            session = self.db.chats.find_one({"_id": session_id})
            if not session:
                raise ValueError(f"Chat session {session_id} does not exist.")

            return session.get("messages", [])
        except PyMongoError as e:
            print(f"Failed to retrieve messages for session {session_id}: {e}")
            traceback.print_exc()
            raise

    def add_error_message_to_session(
            self,
            session_id: str,
            message_id: Optional[str],
            user_question: str,
            error_message: str,
            attachment_object_names: Optional[List[str]] = None  # <-- ADDED
    ) -> None:

        # TODO make this use transactions
        message = {
            'message_id': message_id,
            'agent': "no_agent",
            'question': user_question,
            'prompt': "no_prompt",
            'response': error_message,
            'evaluation': -1,
            'attachments': attachment_object_names if attachment_object_names else []  # <-- ADDED
        }

        try:
            result = self.db.chats.update_one(
                {"_id": session_id},
                {"$push": {"messages": message}}
            )
            if result.matched_count == 0:
                self.db.chats.insert_one({
                    "_id": session_id,
                    "messages": [message],
                    "created_at": datetime.datetime.utcnow()
                })
        except PyMongoError as e:
            print(f"Failed to add error message to session {session_id}: {e}")
            traceback.print_exc()
            raise
        except Exception as e:
            # Catch other potential errors, like the 'log' not being available
            print(f"An unexpected error occurred in add_error_message_to_session: {e}")
            traceback.print_exc()
            raise


    def _update_evaluation(self, session: ClientSession, session_id: str, message_id: str, evaluation: int):
        result = self.db.chats.update_one(
            {"_id": session_id, "messages.message_id": message_id},
            {"$set": {"messages.$.evaluation": evaluation}},
            session=session
        )
        if result.matched_count == 0:
            raise ValueError(f"Message {message_id} not found in session {session_id}.")

    def update_evaluation(self, session_id: str, message_id: str, evaluation: int):
        if not self.db.chats.find_one({"_id": session_id}):
            raise ValueError(f"Chat session {session_id} does not exist.")
        if not self.db.chats.find_one({"_id": session_id, "messages.message_id": message_id}):
            raise ValueError(f"Message {message_id} does not exist in session {session_id}.")

        try:
            with self.client.start_session() as session:
                with session.start_transaction():
                    try:
                        self._update_evaluation(session, session_id, message_id, evaluation)
                    except (PyMongoError, ValueError) as e:
                        print(f"Transaction aborted. An error occurred: {e}")
                        # Re-raise to ensure transaction rollback is handled
                        raise
                    except Exception as e:
                        print(f"An unexpected error occurred: {e}. Aborting transaction.")
                        raise
        except Exception as e:
            print(f"Failed to update evaluation for message {message_id} in session {session_id}: {e}")
            if not isinstance(e, (PyMongoError, ValueError)):
                traceback.print_exc()
            return

        print(f"Evaluation for message {message_id} in session {session_id} updated to {evaluation}.")

    def get_evaluation_stats(self):
        pipeline = [
            {"$unwind": "$messages"},
            {"$project": {"evaluationRaw": "$messages.evaluation"}},
            {
                "$addFields": {
                    "evaluationNum": {
                        "$convert": {"input": "$evaluationRaw", "to": "double", "onError": None, "onNull": None}
                    }
                }
            },
            {"$match": {"evaluationNum": {"$ne": None, "$gte": 0}}},
            {"$project": {"_id": 0, "evaluation": "$evaluationNum"}}
        ]

        try:
            results = list(self.db.chats.aggregate(pipeline))
        except PyMongoError as e:
            print(f"Failed to aggregate evaluation stats: {e}")
            traceback.print_exc()
            raise

        if not results:
            return {"count": 0, "mean": None}

        evaluations = [float(item['evaluation']) for item in results if item.get('evaluation') is not None]
        count = len(evaluations)

        try:
            mean = statistics.mean(evaluations) if evaluations else None
        except statistics.StatisticsError:
            mean = None

        return {
            "count": count,
            "median": mean
        }

    def get_session_thumbnail(self, session_id: str) -> Optional[str]:
        """
        Retrieves the thumbnail URL for a given session from the 'session_metadata' collection.
        """
        try:
            metadata = self.db.session_metadata.find_one({"_id": session_id})
            if metadata and "thumbnail" in metadata:
                return metadata["thumbnail"]
            return None
        except PyMongoError as e:
            print(f"Failed to retrieve thumbnail for session {session_id}: {e}")
            traceback.print_exc()
            raise

    def save_session_thumbnail(self, session_id: str, thumbnail_url: str):
        """
        Saves or updates the thumbnail for a given session in the 'session_metadata' collection.
        """
        if not session_id or not thumbnail_url:
            print("session_id and thumbnail_url must be provided")
            return

        try:
            self.db.session_metadata.update_one(
                {"_id": session_id},
                {"$set": {"thumbnail": thumbnail_url}},
                upsert=True
            )
        except PyMongoError as e:
            print(f"Failed to save thumbnail for session {session_id}: {e}")
            traceback.print_exc()
            raise