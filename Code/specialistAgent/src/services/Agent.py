from Code.specialistAgent.src.services.LLMClient import LLMClient
from Code.specialistAgent.src.services.PineconeHandler import PineconeHandler
from Code.specialistAgent.src.services.utils import loadInitialPrompt, loadGroupConfig, formatPrompt, sendWebhook
from dotenv import load_dotenv
import os
import queue
import threading

class Agent:
    def __init__(self, agentNumber):
        load_dotenv()
        PINECONE_API_KEY = os.getenv(f"PINECONE_API_KEY")
        GEMENI_API_KEY = os.getenv(f"GEMENI_API_KEY")
        GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:4000")

        if not PINECONE_API_KEY:
            raise ValueError(f"Missing environment variable: PINECONE_API_KEY")

        if not GEMENI_API_KEY:
            raise ValueError(f"Missing environment variable: GEMENI_API_KEY")

        self.globalOrchestratorPartialEndpoint = GATEWAY_URL + "/chat"
        self.groupConfig = loadGroupConfig("Code/specialistAgent/src/config/agentConfig.json", f"Agent_{agentNumber}")
        self.contextPrompt = loadInitialPrompt(self.groupConfig["contextPrompt"])
                    
        self.pineconeHandler = PineconeHandler(PINECONE_API_KEY,
                                               self.groupConfig["indexName"],
                                               self.groupConfig["topK"],
                                               self.groupConfig["targetThreshold"],
                                               self.groupConfig["minimumThreshold"],
                                               self.groupConfig["maxHierarchyLevel"])

        self.llmClient = LLMClient(GEMENI_API_KEY)

        self.taskQueue = queue.Queue()
        self.workerThread = threading.Thread(target=self._processQueue, daemon=True)
        self.workerThread.start()
        
        
    def _processQueue(self):
        while True:
            try:
                conversation_id, username,  prompt = self.taskQueue.get()
                print(f"[Worker] Processing request {conversation_id}-{username}")
                
                response = self.submitQuestion(prompt)
                print(f"[Worker] Response for {conversation_id}-{username}: {response}")
                
                sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{username}/{conversation_id}", {
                    "message": response,
                    "role": "bot"
                })
                
            except Exception as error:
                print(f"[Worker] Error handling request {conversation_id}-{username}: {error}")
                
                sendWebhook(f"{self.globalOrchestratorPartialEndpoint}/{username}/{conversation_id}", {
                    "error": str(error),
                    "role": "bot"
                })
                
            finally:
                self.taskQueue.task_done()
                
    
    def handleRequest(self, conversation_id, username, prompt):
        self.taskQueue.put((conversation_id, username, prompt))
        print(f"Task added to queue for request {conversation_id}-{username}")
        
        
    def submitQuestion(self, prompt):
        context = self.pineconeHandler.query(prompt)
        #userInformation = user["personal_info"]
        #userHistory = user["conversation"]
        userHistory = ""

        promptWithoutUserHistory = formatPrompt(self.contextPrompt, prompt, context)
        
        isValidRequest = self.llmClient.checkIfValidRequest(promptWithoutUserHistory)
        if not isValidRequest:
            raise Exception("The prompt received is too long.")
        
        promptWithUserHistory = self.checkMaxUserHistory(prompt, context, userHistory)
        
        if promptWithUserHistory:
            finalPrompt = promptWithUserHistory
        else:
            finalPrompt = promptWithoutUserHistory
            
        print(f"\n\n{finalPrompt}\n\n")
        
        response = self.llmClient.generateResponse(finalPrompt)
        return response

    def checkMaxUserHistory(self, prompt, context, userHistory):
        for i in range(len(userHistory) + 1):
            trimmedHistory = userHistory[i:]
            formattedPrompt = formatPrompt(self.contextPrompt, prompt, context, trimmedHistory)

            if self.llmClient.checkIfValidRequest(formattedPrompt):
                return formattedPrompt

        return None
            
