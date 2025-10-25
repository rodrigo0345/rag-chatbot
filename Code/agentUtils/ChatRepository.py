import os
import traceback

from pymongo import MongoClient
from dotenv import load_dotenv
from pymongo.errors import PyMongoError
from pymongo.synchronous.client_session import ClientSession

class ChatRepository:
    def __init__(self):
        load_dotenv()
        self.mongo_uri = os.getenv("MONGO_URI")
        self.mongo_db = os.getenv("MONGO_DB")
        self._client = None
        self._db = None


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


    def chat_exists(self, session_id: str) -> bool:
        return self.db.chats.find_one({"_id": session_id}) is not None


    def _create_chat(self, session_id: str):
        self.db.chats.insert_one({
            "_id": session_id,
            "messages": [],
            "last_agent": "None"
        })


    def _add_message(self, session: ClientSession, session_id: str, message: dict):
        self.db.chats.update_one(
            {"_id": session_id},
            {"$push": {"messages": message}},
            session=session
        )


    def _set_chat_agent(self, session: ClientSession, session_id: str, agent: str):
        self.db.chats.update_one(
            {"_id": session_id},
            {"$set": {"last_agent": agent}},
            session=session
        )


    def add_message(self, session_id: str, message: dict):
        if not self.db.chats.find_one({"_id": session_id}):
            self._create_chat(session_id)

        try:
            with self.client.start_session() as session:
                with session.start_transaction():
                    try:
                        self._add_message(session, session_id, message)
                        self._set_chat_agent(session, session_id, message.get('agent', "Error"))
                    except PyMongoError as e:
                        print(f"Transaction aborted. An error occurred: {e}")
                        raise
                    except Exception as e:
                        print(f"An unexpected error occurred: {e}. Aborting transaction.")
                        raise

        except Exception as e:
            print("--- TRANSACTION FAILED AND WAS ROLLED BACK ---")
            traceback.print_exc()
            print(f"Specific error was: {e}")


    def set_message_evaluation(self, session_id: str, message_id: str, evaluation: int):
        self.db.chats.update_one(
            {"_id": session_id, "messages.message_id": message_id},
            {"$set": {"messages.$.evaluation": evaluation}}
        )


    def get_chat_agent(self, session_id: str) -> str:
        chat = self.db.chats.find_one({"_id": session_id})
        return chat.get('last_agent') if chat else None


    def get_chat(self, session_id: str):
        return self.db.chats.find_one({"_id": session_id})
