from flask import Flask, request
from flask_cors import CORS
from dotenv import load_dotenv
import os
from flask_socketio import SocketIO
import logging

from .src.orchestrator import Orchestrator


load_dotenv()

app = Flask(__name__)
CORS(app, cors_allowed_origins="*")

logging.basicConfig(level=logging.DEBUG, format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s')
logger = logging.getLogger(__name__)

socketio = SocketIO(app, logger=True, engineio_logger=True, cors_allowed_origins="*")

@app.before_request
def log_request_info():
    logger.info(f"➡️  {request.method} {request.path}")
    logger.debug(f"Headers: {dict(request.headers)}")
    if request.is_json:
        logger.debug(f"JSON body: {request.get_json()}")
    else:
        logger.debug(f"Form data: {request.form}")

@app.after_request
def log_response_info(response):
    logger.info(f"⬅️  {response.status_code} {request.method} {request.path}")
    return response


if __name__ == '__main__':
    import eventlet
    import eventlet.wsgi

    print("Starting Orchestrator Service...")
    orchestrator_init = Orchestrator(
        global_agent_url=os.getenv("GLOBAL_AGENT_URL"),
        koha_agent_url=os.getenv("KOHA_AGENT_URL"),
        redmine_agent_url=os.getenv("REDMINE_AGENT_URL"),
        db_connection_string=os.getenv("DB_CONNECTION_STRING"),
    )

    port = int(os.getenv('PORT', 5000))
    print(f"Starting Orchestrator Service on port: {port}")

    socketio.init_app(app, cors_allowed_origins="*")
    socketio.run(app, host="0.0.0.0", port=port, debug=True)
