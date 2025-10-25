from Code.specialistAgent.src.services.LLMClient import LLMClient
from Code.specialistAgent.src.services.PineconeHandler import PineconeHandler
from Code.specialistAgent.src.services.utils import loadInitialPrompt, loadGroupConfig, formatPrompt, sendWebhook
from dotenv import load_dotenv
import os
import queue
import threading

import redis
import json
from langchain_community.chat_message_histories import RedisChatMessageHistory

import translators


class Agent:
    def __init__(self, agentNumber):
        load_dotenv()
        PINECONE_API_KEY = os.getenv(f"PINECONE_API_KEY")
        GEMINI_API_KEY = os.getenv(f"GEMINI_API_KEY")
        GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:4000")
        REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
        REDIS_PORT = os.getenv("REDIS_PORT")
        REDIS_HOST = os.getenv("REDIS_HOST", "localhost")

        if not PINECONE_API_KEY:
            raise ValueError(f"Missing environment variable: PINECONE_API_KEY")

        if not GEMINI_API_KEY:
            raise ValueError(f"Missing environment variable: GEMINI_API_KEY")

        self.globalOrchestratorPartialEndpoint = GATEWAY_URL + "/chat"
        self.groupConfig = loadGroupConfig("Code/specialistAgent/src/config/agentConfig.json", f"Agent_{agentNumber}")
        self.contextPrompt = loadInitialPrompt(self.groupConfig["contextPrompt"])
                    
        self.pineconeHandler = PineconeHandler(PINECONE_API_KEY,
                                               self.groupConfig["indexName"],
                                               self.groupConfig["topK"],
                                               self.groupConfig["targetThreshold"],
                                               self.groupConfig["minimumThreshold"],
                                               self.groupConfig["maxHierarchyLevel"])

        self.llmClient = LLMClient(GEMINI_API_KEY)

        self.taskQueue = queue.Queue()
        self.workerThread = threading.Thread(target=self._processQueue, daemon=True)
        self.workerThread.start()

        # Redis client information
        self.redis_client_info = {'password': REDIS_PASSWORD, 'port': REDIS_PORT, 'host': REDIS_HOST}
        self.redis_client = redis.Redis(
            host=self.redis_client_info['host'],
            port=int(self.redis_client_info['port']),
            password=self.redis_client_info['password'],
            decode_responses=True  # Recommended for working with text
        )


    def get_chat_history(self, session_id):
        return RedisChatMessageHistory(session_id=session_id, url=f"redis://:{self.redis_client_info['password']}@{self.redis_client_info['host']}:{self.redis_client_info['port']}/0")


    def save_chat_history(self, history, question, prompt, response, validation):
        response = response.replace("\n", " ")
        response = response.split("Referências", 1)[0]

        history.add_user_message(json.dumps({'question': question, 'prompt': prompt}))
        history.add_ai_message(json.dumps({'response': response, 'validation': validation}))


    def process_history(self, history):
        max_messages = 2 * self.groupConfig["max_chat_history_messages"]

        chat_history = []
        for m in history.messages[-max_messages:]:
            is_ai_message = m.__class__.__name__.find("AI") != -1
            message_content = json.loads(m.content)
            message_text = message_content['response'] if is_ai_message else message_content['question']
            message_data = {'role': m.__class__.__name__, 'text': message_text}

            chat_history.append(message_data)

        return chat_history


    def _processQueue(self):
        while True:
            conversation_id, prompt = self.taskQueue.get()

            try:
                try:
                    print(f"[Worker] Processing request {conversation_id}")

                    response = self.submitQuestion(prompt, conversation_id)
                    print(f"[Worker] Response for {conversation_id}: {response}")

                    sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{conversation_id}", {
                        "message": response,
                        "role": "bot"
                    })

                except Exception as error:
                    print(f"[Worker] Error handling request {conversation_id}: {error}")

                    sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{conversation_id}", {
                        "error": str(error),
                        "role": "bot"
                    })

                finally:
                    self.taskQueue.task_done()
            except Exception as super_error:
                print(f"[Worker] Super error handling request {conversation_id}: {super_error}")


    def handleRequest(self, conversation_id, prompt):
        self.taskQueue.put((conversation_id, prompt))
        print(f"Task added to queue for request {conversation_id}")


    def submitQuestion(self, prompt, conversation_id):
        context = self.pineconeHandler.query(prompt)
        eng_prompt = translators.translate_text(prompt, translator="google", from_language="pt", to_language="en")
        context += self.pineconeHandler.query(eng_prompt)

        user_history = self.get_chat_history(conversation_id)
        chat_history = self.process_history(user_history)
        
        finalPrompt = formatPrompt(self.contextPrompt, prompt, context, chat_history)

        print(f"\n\n{finalPrompt}\n\n")
        
        response = self.llmClient.generateResponse(finalPrompt)

        validation = -1  # Means it was not provided

        self.save_chat_history(user_history, prompt, finalPrompt, response, validation)

        return response


    def checkMaxUserHistory(self, prompt, context, userHistory):
        for i in range(len(userHistory) + 1):
            trimmedHistory = userHistory[i:]
            formattedPrompt = formatPrompt(self.contextPrompt, prompt, context, trimmedHistory)

            if self.llmClient.checkIfValidRequest(formattedPrompt):
                return formattedPrompt

        return None
