import re
import tiktoken
from google import genai
from google.genai import types

class LLMClient:
    def __init__(self, apiKey):
        self.client=genai.Client(api_key=apiKey)
        self.model = "gemini-2.5-pro"

    def generateResponse(self, prompt: str) -> str:
        try:
            response = self.client.models.generate_content(model=self.model,contents=prompt)
            return response.text

        except Exception as e:
            raise Exception(e)
        
        
    def checkIfValidRequest(self, text: str) -> bool:    
        tokensUsed = self.countTokensUsed(text)
        maxNewTokens = 2048 
        totalLimit = 8193 
        fallBackTokens = 500
        
        totalTokensUsed = tokensUsed + maxNewTokens
        allowedTokenLimit = totalLimit - fallBackTokens
        
        print("Tokens used", tokensUsed)
        if totalTokensUsed > allowedTokenLimit:
            return False
        else:
            return True
    
        
    def countTokensUsed(self, text: str) -> int:
        encoding = tiktoken.get_encoding("cl100k_base")  # LLaMA models use the "cl100k_base" encoding

        tokens = encoding.encode(text)
        
        return len(tokens)  

    def cleanResponse(self, response):
        return re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL).strip()

