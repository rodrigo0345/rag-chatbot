from dotenv import load_dotenv
import os

from Code.globalAgent.src.LLMClient import LLMClient

class AgentClassifier:
    def __init__(self):
        load_dotenv()

        self.llm_client = LLMClient(os.getenv("API_KEY"))
        self.agents = {
            "koha": {
                "name": "Koha",
                "description": "Handles questions related to the koha software"
            },
            "redmine" :{
                "name": "Redmine",
                "description": "Handles questions related to the redmine software"
            }
        }

    def create_thumbnail_prompt(self, question):
        prompt = f"""
        You are a system that generates a small summary (4-8 words) of a question, just like a typical chatbot would do to provide a thumbnail for the question.
        Question: {question}
        Instructions:
        1. Analyze the question carefully
        2. Generate a concise summary that captures the essence of the question
        3. The summary should be 4-8 words long
        4. Do not include any additional information or explanations
        Summary:"""

        return prompt


    def create_classification_prompt(self, question, first_message):
        agents_list = "\n".join([
            f"- {agent_id}: {data['name']} - {data['description']}"
            for agent_id, data in self.agents.items()
        ])
        
        prompt = f"""
        You are a classification system that determines which specialized agent should handle a given question.
        Available agents:
        {agents_list}
        Instructions:
        1. Analyze the question carefully
        2. Determine which agent topic best matches the question{""if first_message else " "}
        3. This step is extremely important: Your answer needs to be a SINGLE word. You can ONLY return one of the following options, without any explanation!
        - Koha
        - Redmine
        Question: {question} 
        Topic:"""
        
        return prompt

    def classify_message(self, message, is_first_message):
        print("classifying message:", message)

        classification_prompt = self.create_classification_prompt(message, is_first_message)
        llm_response_agent= self.llm_client.generateResponse(classification_prompt)
        agent = llm_response_agent.strip().lower()
        if agent not in self.agents:
            agent = "Koha"

        thumbnail = None

        if is_first_message:
            thumbnail_prompt = self.create_thumbnail_prompt(message)
            thumbnail = self.llm_client.generateResponse(thumbnail_prompt)

        return agent, thumbnail
