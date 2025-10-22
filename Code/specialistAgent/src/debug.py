import time
from dotenv import load_dotenv
from services.Agent import Agent

load_dotenv()

agentNumber = 1
agent = Agent(agentNumber)

conversation_id = "4123-242123-3213213"
username = "Peixoto"

# prompt = "Como posso adicionar um novo registo bibiografico sem duplicar?"
# agent.handleRequest(conversation_id, username, prompt)
# time.sleep(100)

while True:
    prompt = input("Qual a sua pergunta? > ")
    agent.handleRequest(conversation_id, username, prompt)
    time.sleep(20)