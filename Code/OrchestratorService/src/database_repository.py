import os
import traceback
import statistics
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from pymongo.synchronous.client_session import ClientSession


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

    def _update_evaluation(self, session: ClientSession, session_id: str, message_id: str, evaluation: int):
        self.db.chats.update_one(
            {"_id": session_id, "messages.message_id": message_id},
            {"$set": {"messages.$.evaluation": evaluation}},
            session=session
        )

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
                    except PyMongoError as e:
                        print(f"Transaction aborted. An error occurred: {e}")
                    except Exception as e:
                        print(f"An unexpected error occurred: {e}. Aborting transaction.")
        except Exception as e:
            print(f"Failed to update evaluation for message {message_id} in session {session_id}: {e}")
            traceback.print_exc()
            raise

        print(f"Evaluation for message {message_id} in session {session_id} updated to {evaluation}.")

    def get_evaluation_stats(self):
        pipeline = [
            {
                "$unwind": "$messages"
            },
            {
                "$match": {
                    "messages.evaluation": {"$gte": 0}
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "evaluation": "$messages.evaluation"
                }
            }
        ]

        try:

            results = list(self.db.chats.aggregate(pipeline))

        except PyMongoError as e:
            print(f"Failed to aggregate evaluation stats: {e}")
            traceback.print_exc()
            raise


        if not results:
            return {
                "count": 0,
                "median": None
            }

        # Extract just the numbers into a flat list
        evaluations = [item['evaluation'] for item in results]

        # Get the count
        count = len(evaluations)

        try:
            median = statistics.median(evaluations)
        except statistics.StatisticsError:
            median = None

        return {
            "count": count,
            "median": median
        }