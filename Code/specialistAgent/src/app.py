import sys
import os
from dotenv import load_dotenv
from flask import Flask
from Code.specialistAgent.src.server.routers.index import register_routes
from Code.specialistAgent.src.services.Agent import Agent


def create_app(agent_number):
    app = Flask(__name__)

    # Basic config
    app.config['DEBUG'] = False
    
    specialist_agent = Agent(agent_number)

    # Register routes from external module
    register_routes(app, "/api", specialist_agent)

    return app


if __name__ == '__main__':
    load_dotenv()
    agent_number = int(os.getenv("AGENT_NUMBER"))
    app = create_app(agent_number)

    app.run(host="0.0.0.0", port=3000 + agent_number)
