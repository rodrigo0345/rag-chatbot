
from google import genai


class LLMClient:
    def __init__(self, apiKey):
        self.client = genai.Client(api_key=apiKey)
        self.model = "gemini-2.5-flash-lite"

    def generateResponse(self, prompt: str) -> str:
        response = self.client.models.generate_content(model=self.model, contents=prompt)
        return response.choices[0].message.content



