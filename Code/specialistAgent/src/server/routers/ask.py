from flask import jsonify, request
from Code.specialistAgent.src.server.models.User import UserModel
from pydantic import ValidationError

def askQuestionToSpecialistAgent(app, prefix, specialistAgent):
    @app.route(f"{prefix}", methods=["POST"])
    def askQuestion():
        data = request.get_json()
        conversation_id = data.get("conversation_id") #TODO alterar uuid client
        username = data.get("username") #TODO testar
        user = data.get("user")
        prompt = data.get("prompt")

        if not conversation_id or not username or not isinstance(user, dict) or not prompt:
            print("Missing required fields in the request.")
            return jsonify({
                "error": "Missing conversationId, username, user or prompt fields."
            }), 400
        
        try:
            UserModel(**user)
        except ValidationError as e:
            print("Invalid user schema:", e)
            return jsonify({
                "error": "Invalid user schema."
            }), 400

        specialistAgent.handleRequest(conversation_id, username, user, prompt)

        return jsonify({
            "message": "Request received successfully."
        }), 200
       