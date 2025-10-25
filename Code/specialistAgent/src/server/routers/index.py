from flask import request
from datetime import datetime
from Code.specialistAgent.src.server.utils.logger import logger
from Code.specialistAgent.src.server.routers.ask import ask_question_to_specialist_agent

def register_routes(app, path, specialist_agent):
    # Optional: Request timing
    @app.before_request
    def before_request():
        request.start_time = datetime.now()

    @app.after_request
    def after_request(response):
        if hasattr(request, 'start_time'):
            duration = datetime.now() - request.start_time
            logger.info(f"Done in {duration.total_seconds():.2f}s - {response.status_code}")
        return response

    # Register specialist agent routes
    ask_question_to_specialist_agent(app, f"{path}/ask", specialist_agent)
