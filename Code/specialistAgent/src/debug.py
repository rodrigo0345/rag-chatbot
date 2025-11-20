import datetime
import time
from dotenv import load_dotenv
from services.Agent import Agent

load_dotenv()

agentNumber = 2
agent = Agent(agentNumber)

session_id = "b584eada-43a8-4ece-b947-9ce34cc59e40"
message_id = "2977aa69-677a-4a43-b6bf-2bec697531d7"

# prompt = "Como posso adicionar um novo registo bibiografico sem duplicar?"
# agent.handleRequest(session_id, prompt)
# time.sleep(100)

deep_search = True
timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
attachments = []

while True:
    prompt = input("Qual a sua pergunta? > ")
    agent.handle_request(session_id, message_id, prompt, timestamp, deep_search, attachments)
    time.sleep(20)