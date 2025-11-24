import datetime
import os
import queue
import threading
import traceback

import redis
import json
import translators

from dotenv import load_dotenv

from Code.specialistAgent.src.services.LLMClient import LLMClient
from Code.specialistAgent.src.services.PineconeHandler import PineconeHandler
from Code.specialistAgent.src.services.utils import loadInitialPrompt, loadGroupConfig, formatPrompt, sendWebhook, formatQuestionPrompt
from Code.agentUtils.ChatRepository import ChatRepository
from Code.specialistAgent.src.services.Minio import MinIOHandler

from langchain_community.chat_message_histories import RedisChatMessageHistory


class Agent:
    def __init__(self, agent_number):
        load_dotenv()

        self._env = {
            'PINECONE_API_KEY': os.getenv(f"PINECONE_API_KEY"),
            'GEMINI_API_KEY': os.getenv(f"GEMINI_API_KEY"),
            'GATEWAY_URL': os.getenv("GATEWAY_URL"),
            'REDIS_PASSWORD': os.getenv("REDIS_PASSWORD"),
            'REDIS_PORT': os.getenv("REDIS_PORT"),
            'REDIS_HOST': os.getenv("REDIS_HOST"),
            'MINIO_ACCESS_KEY': os.getenv("MINIO_ROOT_USER"),
            'MINIO_PASSWORD': os.getenv("MINIO_ROOT_PASSWORD"),
            'MINIO_ENDPOINT':os.getenv('MINIO_ENDPOINT'),
            'MINIO_BUCKET': os.getenv('MINIO_BUCKET'),
            'MINIO_SECURE': os.getenv('MINIO_SECURE')
        }

        for k, v in self._env.items():
            if not v:
                raise ValueError(f"Missing environment variable: {k}")

        self.globalOrchestratorPartialEndpoint = self._env['GATEWAY_URL'] + "/chat"
        self.groupConfig = loadGroupConfig("Code/specialistAgent/src/config/agentConfig.json", f"Agent_{agent_number}")
        self.contextPrompt = loadInitialPrompt(self.groupConfig["contextPrompt"])
        self.aggregatorPrompt = loadInitialPrompt(self.groupConfig["aggregatorPrompt"])
        self.attachmentPrompt = loadInitialPrompt(self.groupConfig["attachmentPrompt"])



        self.pineconeHandler = PineconeHandler(self._env['PINECONE_API_KEY'],
                                               self.groupConfig["indexName"],
                                               self.groupConfig["topK"],
                                               self.groupConfig["targetThreshold"],
                                               self.groupConfig["minimumThreshold"],
                                               self.groupConfig["maxHierarchyLevel"])

        self.agent_name = self.groupConfig["indexName"]

        self.llmClient = LLMClient(self._env['GEMINI_API_KEY'])

        self.minio_handler = MinIOHandler(
            endpoint=self._env["MINIO_ENDPOINT"],
            access_key=self._env["MINIO_ACCESS_KEY"],
            secret_key=self._env["MINIO_PASSWORD"],
            bucket=self._env["MINIO_BUCKET"],
            secure=self._env.get("MINIO_SECURE", "False").lower() in ('true', '1')
        )


        self.chat_db = ChatRepository()

        self.taskQueue = queue.Queue()
        self.workerThread = threading.Thread(target=self._process_queue, daemon=True)
        self.workerThread.start()

        # Redis client information
        self.redis_client = redis.Redis(
            host=self._env['REDIS_HOST'],
            port=int(self._env['REDIS_PORT']),
            password=self._env['REDIS_PASSWORD'],
            decode_responses=True  # Recommended for working with text
        )


    def get_chat_history(self, session_id):
        return RedisChatMessageHistory(session_id=session_id, url=f"redis://:{self._env['REDIS_PASSWORD']}@{self._env['REDIS_HOST']}:{self._env['REDIS_PORT']}/0")


    def save_chat_history(self, history, session_id, message_id, question, question_timestamp, prompt, response, response_timestamp, attachments):
        #response = response.replace("\n", " ")
        #response = response.split("Referências", 1)[0]

        message_data = {'question_timestamp': question_timestamp, 'message_id': message_id, 'agent': self.agent_name, 'question': question,
                        'prompt': prompt, 'response': response, 'evaluation': -1, 'response_timestamp': response_timestamp,
                        'attachments': attachments}

        # Add message data to mongo_db
        # This is now the work of the specialized agent, with the intuition of keeping consistency between databases
        self.chat_db.add_message(session_id, message_data)

        history.add_user_message(question)
        history.add_ai_message(response)


    def process_history(self, history):
        max_messages = 2 * self.groupConfig["max_chat_history_messages"]

        chat_history = []
        for m in history.messages[-max_messages:]:
            message_data = {'role': m.__class__.__name__, 'text': m.content}

            chat_history.append(message_data)

        return chat_history


    def _process_queue(self):
        while True:
            session_id, message_id, prompt, question_timestamp, deep_search, attachments = self.taskQueue.get()

            try:
                try:
                    print(f"[Worker] Processing request {session_id}")

                    print("[Worker] Going to submit question to LLM")
                    response, response_timestamp = self.submit_question(prompt, question_timestamp, session_id, message_id, deep_search, attachments)

                    print(
                        f"[Worker] Sending response to {self.globalOrchestratorPartialEndpoint}/{session_id}/{message_id}"
                    )
                    sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{session_id}/{message_id}", {
                        "message": response,
                        "timestamp": response_timestamp,
                        "role": "bot"
                    })

                except Exception as error:
                    print(f"[Worker] Error handling request {session_id}: {error}")
                    print(f"[Worker] Stack trace: {traceback.format_exc()}")

                    sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{session_id}/{message_id}", {
                        "error": str(error),
                        "role": "bot"
                    })

                finally:
                    self.taskQueue.task_done()
            except Exception as super_error:
                print(f"[Worker] Super error handling request {session_id}/{message_id}: {super_error}")


    def handle_request(self, session_id, message_id, prompt, timestamp, deep_search, attachments):
        self.taskQueue.put((session_id, message_id, prompt, timestamp, deep_search, attachments))
        print(f"Task added to queue for request {session_id}/{message_id}")


    def submit_question(self, prompt, timestamp, session_id, message_id, deep_search, attachments:list[str]):
        promptOriginal = prompt

        if attachments is not None and len(attachments) > 0:
            questions = []
            for attachment in attachments:
                response = self.llmClient.generateQuestion(attachment,self.attachmentPrompt,self.minio_handler)
                questions.append(response)

            questionPrompt = formatQuestionPrompt(self.aggregatorPrompt,prompt,questions)
            print(f"PROMPT GENERATED :  \n {questionPrompt}")

            prompt = self.llmClient.generateResponse(questionPrompt, False)

        context = self.pineconeHandler.query(prompt)
        eng_prompt = translators.translate_text(prompt, translator="google", from_language="pt", to_language="en")
        context += self.pineconeHandler.query(eng_prompt)

        user_history = self.get_chat_history(session_id)
        chat_history = self.process_history(user_history)

        final_prompt = formatPrompt(self.contextPrompt, prompt, context, chat_history)

        print(f"\n\n{final_prompt}\n\n")
        
        response = self.llmClient.generateResponse(final_prompt, deep_search)

        response_timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
        self.save_chat_history(user_history, session_id, message_id, promptOriginal, timestamp, final_prompt, response, response_timestamp, attachments)

        return response, response_timestamp


    def check_max_user_history(self, prompt, context, user_history):
        for i in range(len(user_history) + 1):
            trimmed_history = user_history[i:]
            formatted_prompt = formatPrompt(self.contextPrompt, prompt, context, trimmed_history)

            if self.llmClient.checkIfValidRequest(formatted_prompt):
                return formatted_prompt

        return None
