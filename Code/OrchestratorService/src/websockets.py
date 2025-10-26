import uuid
import logging
from flask import request, Flask
from flask_socketio import SocketIO, emit
from Code.OrchestratorService.src.orchestrator import Orchestrator # Kept this dependency

def init_routes(app: Flask, socketio: SocketIO, log: logging.Logger):
    """
    Initializes all application routes and Socket.IO handlers.
    This function is called from main.py, passing in the
    created app and socketio instances.
    """

    log.info("Registering application routes and Socket.IO handlers...")

    # --- 1. HTTP Routes (Registered with the Flask 'app') ---

    @app.route('/globalresponse', methods=['POST'])
    def globalresponse():
        log.info(f"HTTP [POST] /globalresponse received")
        try:
            body = request.json
            prompt = body.get('message')
            agent = body.get('agent')
            sessionId = body.get('conversation_id')
            log.info(f"  - Agent: {agent}, SessionID: {sessionId}, Prompt: {prompt[:50]}...")

            orchestrator: Orchestrator = Orchestrator.get()
            orchestrator.global_agent_reply(sessionId, agent, prompt)

            return {"status": "Global response received"}, 200
        except Exception as e:
            log.error(f"  - Error in /globalresponse: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @app.route('/chat/<string:sessionId>/<string:messageId>', methods=['PUT'])
    def specializedresponse(sessionId: str, messageId: str):
        log.info(f"HTTP [PUT] /{sessionId}/{messageId} received")
        try:
            data = request.json
            prompt = data.get('message')
            if not prompt:
                error = data.get('error')
                if error:
                    log.warning(f"  - Specialized agent reported error for session {sessionId}, message {messageId}: {error}")
                    return {"status": "Specialized agent error received"}, 200

            if not prompt:
                log.warning(f"  - Failed: 'message' not found in POST body.")
                return {"status": "Error: 'message' not found in POST body"}, 400

            log.info(f"  - Prompt: {prompt[:50]}...")
            orchestrator: Orchestrator = Orchestrator.get()
            orchestrator.specialized_agent_reply(sessionId, messageId, prompt)

            return {"status": "Specialized response received"}, 200
        except Exception as e:
            log.error(f"  - Error in /specializedresponse: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    # --- 2. Socket.IO Event Handlers (Registered with 'socketio') ---

    @socketio.on('connect')
    def handle_connect():
        """Fires when a new client connects."""
        print(f"Socket client connected: {request.sid}") # Keep print for quick debug
        log.info(f"Socket client connected: {request.sid}")

    @socketio.on('prompt')
    def handle_prompt(data):
        """
        Handles the 'prompt' event from the client.
        'data' is the JSON object sent from the client (e..g, { 'prompt': 'Hello' })
        """
        print(f"Prompt event received from {request.sid}") # Keep print for quick debug
        sessionId = request.sid
        messageId = uuid.uuid4().hex  # For error replies
        log.info(f"Socket '@prompt' event from client: {sessionId}")

        if not isinstance(data, dict) or 'prompt' not in data:
            log.error(f"  - Invalid payload from {sessionId}. Expected dict with 'prompt', got: {data}")
            emit('error',
                 {'message': "Invalid request: 'prompt' key missing", 'conversationId': sessionId, 'messageId': messageId})
            return

        prompt_text = data['prompt']
        print(f"Prompt text: {prompt_text[:50]}...") # Keep print for quick debug
        log.info(f"  - Prompt: {prompt_text[:50]}...")

        try:
            orchestrator = Orchestrator.get()
            result_tuple = orchestrator.ask_system(sessionId, prompt_text)
            r_sessionId, r_messageId, r_message = result_tuple

            log.info(f"  - Sending 'result' to {sessionId}: {r_message[:50]}...")
            emit('result',
                 {'message': r_message, 'conversationId': r_sessionId, 'messageId': r_messageId})

        except Exception as e:
            log.error(f"  - Exception processing prompt for {sessionId}: {e}", exc_info=True)
            emit('error', {'message': str(e), 'conversationId': sessionId, 'messageId': messageId})
            return

    @socketio.on('disconnect')
    def handle_disconnect():
        """Fires when a client disconnects."""
        log.info(f"Socket client disconnected: {request.sid}")
