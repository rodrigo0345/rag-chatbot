import eventlet
eventlet.monkey_patch()

from .src.minio_service import MinioService



from flask import Flask, request
from flask_cors import CORS
from dotenv import load_dotenv
import os
from flask_socketio import SocketIO
import logging
import sys

from .src.orchestrator import Orchestrator
from .src.websockets import init_routes

load_dotenv()


app = Flask(__name__)
CORS(app, cors_allowed_origins="*")

logging.basicConfig(level=logging.WARNING, format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)
log.setLevel(logging.DEBUG)

socketio = SocketIO(app, cors_allowed_origins="*")

if __name__ == '__main__':
    import eventlet.wsgi

    minio_service = MinioService(log)

    init_routes(app, socketio, minio_service, log)

    print("Starting Orchestrator Service...")
    print("Registered routes:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule.rule} -> {rule.endpoint}")
    print()

    orchestrator_init = Orchestrator(
        global_agent_url=os.getenv("GLOBAL_AGENT_URL"),
        koha_agent_url=os.getenv("KOHA_AGENT_URL"),
        redmine_agent_url=os.getenv("REDMINE_AGENT_URL"),
        db_connection_string=os.getenv("DB_CONNECTION_STRING"),
    )

    port = int(os.getenv('PORT', 5001))
    print(f"Starting Orchestrator Service on port: {port}")

    socketio.run(app, host="0.0.0.0", port=port, debug=False)
