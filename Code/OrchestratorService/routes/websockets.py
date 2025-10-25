from flask import Flask, render_template, request
from flask_socketio import SocketIO, send, emit, join_room, leave_room

from Code.specialistAgent.src.debug import conversation_id
from ..main import app

socketio = SocketIO(app)

# Dictionary to store users and their assigned rooms
waiting_pool = {}

@app.route('/')
def index():
    return render_template('index.html')

# Handle new user joining
@socketio.on('prompt')
def handle_join(prompt):
    sessionId = request.sid

    # send request to global agent

    emit("response", conversation_id=conversation_id, sessionId=sessionId, response=response)

# Handle user messages
@socketio.on('message')
def handle_message(data):
    username = users.get(request.sid, "Anonymous")  # Get the user's name
    emit("message", f"{username}: {data}", broadcast=True)  # Send to everyone

# Handle disconnects
@socketio.on('disconnect')
def handle_disconnect():
    username = users.pop(request.sid, "Anonymous")
    emit("message", f"{username} left the chat", broadcast=True)

if __name__ == '__main__':
    socketio.run(app, debug=True)