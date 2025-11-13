import mimetypes
import re
import tiktoken
from google import genai
from google.genai import types
from Code.specialistAgent.src.services.Minio import MinIOHandler

class LLMClient:
    def __init__(self, apiKey):
        self.client=genai.Client(api_key=apiKey)
        self.model = "gemini-2.5-pro"

        self.search_tool = types.Tool(google_search=types.GoogleSearch())

    def generateResponse(self, prompt: str, deep_research: bool) -> str:
        try:
            config = None

            if deep_research:
                config = types.GenerateContentConfig(
                    tools=[self.search_tool]
                )

            response = None

            while response is None:
                response = self.client.models.generate_content(model=self.model,contents=prompt, config=config)

            print("Response:", response.text)
            return response.text

        except Exception as e:
            raise Exception(e)

    def generateQuestion(self, object_name: str, prompt: str, minio_handler: MinIOHandler) -> str:
        file_bytes = minio_handler.get_attachment_bytes(object_name)
        mime_type, _ = mimetypes.guess_type(object_name)

        print("Mime Type:", mime_type)

        if not mime_type:
            print(f"Não foi possível determinar o tipo MIME do ficheiro '{object_name}'.")
            mime_type = "image/png"  # default to PNG if can't determine

        contents = [
            types.Part.from_bytes(
                data=file_bytes,
                mime_type=mime_type,
            ),
            prompt
        ]

        ai_response = self.client.models.generate_content(model=self.model, contents=contents)

        return ai_response.text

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

