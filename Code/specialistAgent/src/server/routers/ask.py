import datetime

from flask import jsonify, request
from Code.specialistAgent.src.server.models.User import UserModel
from pydantic import ValidationError

def ask_question_to_specialist_agent(app, prefix, specialist_agent):
    @app.route(f"{prefix}", methods=["POST"])
    def ask_question():
        data = request.get_json()
        print(data)
        session_id = data.get("session_id")
        message_id = data.get("message_id")
        prompt = data.get("prompt")
        timestamp = data.get("timestamp", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"))
        deep_search = data.get("deep_search", True)
        attachments = data.get("attachments", [])

        if not session_id or not message_id or not prompt:
            print("Missing required fields in the request.")
            return jsonify({
                "error": "Missing sessionId, messageId or prompt fields."
            }), 400

        specialist_agent.handle_request(session_id, message_id, prompt, timestamp, deep_search, attachments)

        return jsonify({
            "message": "Request received successfully."
        }), 200
       