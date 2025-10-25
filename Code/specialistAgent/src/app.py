import sys
import os
from dotenv import load_dotenv
from flask import Flask
from Code.specialistAgent.src.server.routers.index import registerRoutes
from Code.specialistAgent.src.services.Agent import Agent


def create_app(agentNumber):
    app = Flask(__name__)

    # Basic config
    app.config['DEBUG'] = False
    
    specialistAgent = Agent(agentNumber)

    # Register routes from external module
    registerRoutes(app, "/api", specialistAgent)

    return app

if __name__ == '__main__':
    load_dotenv()
    agentNumber = int(os.getenv("AGENT_NUMBER"))
    app = create_app(agentNumber)

    # Group1 - Port 3001
    # Group2 - Port 3002 
    # .....
    app.run(host="0.0.0.0", port=3000+agentNumber)

