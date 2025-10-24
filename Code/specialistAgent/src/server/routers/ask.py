from flask import jsonify, request
from Code.specialistAgent.src.server.models.User import UserModel
from pydantic import ValidationError

def askQuestionToSpecialistAgent(app, prefix, specialistAgent):
    @app.route(f"{prefix}", methods=["POST"])
    def askQuestion():
        data = request.get_json()
        conversation_id = data.get("conversation_id") #TODO alterar uuid client
        prompt = data.get("prompt")

        if not conversation_id  or not prompt:
            print("Missing required fields in the request.")
            return jsonify({
                "error": "Missing conversationId or prompt fields."
            }), 400


        specialistAgent.handleRequest(conversation_id, prompt)

        return jsonify({
            "message": "Request received successfully."
        }), 200
       