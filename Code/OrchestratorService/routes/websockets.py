import uuid

from flask import request
from flask_socketio import SocketIO, emit

from ..src.orchestrator import Orchestrator
from ..main import app, socketio


@app.route('/globalresponse', methods=['POST'])
def globalresponse():
    prompt = request.args.get('message')
    agent = request.args.get('agent').lower()
    sessionId = request.args.get('conversationId')

    orchestrator: Orchestrator = Orchestrator.get()
    orchestrator.global_agent_reply(sessionId, agent, prompt)

    return {"status": "Global response received"}, 200


# url/sessionId/messageId
@app.route('/<string:sessionId>/<string:messageId>', methods=['POST'])
def specializedresponse(sessionId: str, messageId: str):
    data = request.json
    prompt = data.get('message')

    if not prompt:
        return {"status": "Error: 'message' not found in POST body"}, 400

    orchestrator: Orchestrator = Orchestrator.get()
    orchestrator.specialized_agent_reply(sessionId, messageId, prompt)

    return {"status": "Specialized response received"}, 200


# Handle new user joining
@socketio.on('prompt')
def prompt():
    sessionId = request.sid
    messageId = uuid.uuid4().hex
    prompt = request.args.get('prompt')

    orchestrator = Orchestrator.get()

    try:
        result = orchestrator.ask_global_agent(sessionId, prompt, messageId)
        emit('result',
             {'message': result[0], 'conversationId': result[1], 'messageId': result[2]})
    except Exception as e:
        emit('error', {'message': str(e), 'conversationId': sessionId, 'messageId': messageId})
        return

@socketio.on('connect')
def handle_connect():
    print(f"Client connected with session ID: {request.sid}")

@socketio.on('disconnect')
def handle_disconnect():

    emit('disconnected', {'message': 'You have been disconnected.'})