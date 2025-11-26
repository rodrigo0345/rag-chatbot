import uuid
import datetime
import base64
import logging
import io  # <--- ADD THIS
from typing import List
from flask import request, Flask, send_file, abort  # <--- ADD send_file, abort
from flask_socketio import SocketIO, emit

from Code.OrchestratorService.src.minio_service import MinioService
from Code.OrchestratorService.src.database_repository import DatabaseRepository
from Code.OrchestratorService.src.orchestrator import Orchestrator, WaitingStage


def init_routes(app: Flask, socketio: SocketIO, minio: MinioService, log: logging.Logger):
    log.info("Registering application routes and Socket.IO handlers...")
    database_repo = DatabaseRepository()

    @app.route('/uploads/<path:filename>', methods=['GET'])
    def get_uploaded_file(filename):
        # log.info(f"HTTP [GET] /uploads/{filename} received")
        try:
            response = minio.get_file("/uploads/" + filename)
            file_data = io.BytesIO(response.read())
            content_type = response.headers.get('content-type', 'application/octet-stream')
            response.close()
            return send_file(file_data, mimetype=content_type)

        except Exception as e:
            log.error(f"Error retrieving file {filename}: {e}")
            return abort(404)

    @app.route('/stats', methods=['GET'])
    def get_stats():
        log.info(f"HTTP [GET] /stats received")
        try:
            stats = database_repo.get_evaluation_stats()
            return stats, 200
        except Exception as e:
            log.error(f"  - Error in /stats: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @app.route('/rate_message', methods=['PUT'])
    def rate_message():
        log.info(f"HTTP [PUT] /rate_message received")
        try:
            body = request.json
            sessionId = body.get('session_id')
            messageId = body.get('message_id')
            evaluation = body.get('evaluation')

            if 0 > evaluation > 5:
                log.warning(f"  - Invalid evaluation value: {evaluation}")
                return {"status": "Error: Evaluation must be between 0 and 5"}, 400

            log.info(f"  - SessionID: {sessionId}, MessageID: {messageId}, Evaluation: {evaluation}/5")

            database_repo.update_evaluation(sessionId, messageId, evaluation)
            return {"status": "Rating received"}, 200

        except Exception as e:
            log.error(f"  - Error in /rate_message: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @app.route('/globalresponse', methods=['POST'])
    def globalresponse():
        log.info(f"HTTP [POST] /globalresponse received")
        try:
            body = request.json
            prompt = body.get('message')
            agent = body.get('agent')
            sessionId = body.get('session_id')
            thumbnail = body.get('thumbnail')
            log.info(f"  - Agent: {agent}, SessionID: {sessionId}, Prompt: {prompt[:50]}...")

            # save the thumbnail if not already present
            result = database_repo.get_session_thumbnail(sessionId)
            if result is None:
                database_repo.save_session_thumbnail(sessionId, thumbnail)
                log.info(f"  - Saved thumbnail for session {sessionId}")

            orchestrator: Orchestrator = Orchestrator.get()
            orchestrator.global_agent_reply(sessionId, agent, prompt, thumbnail)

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
            timestamp = data.get('timestamp')
            if not prompt:
                error = data.get('error')
                if error:
                    log.warning(
                        f"  - Specialized agent reported error for session {sessionId}, message {messageId}: {error}")
                    return {"status": "Specialized agent error received"}, 200

            if not prompt:
                log.warning(f"  - Failed: 'message' not found in POST body.")
                return {"status": "Error: 'message' not found in POST body"}, 400

            log.info(f"  - Prompt: {prompt[:50]}...")
            orchestrator: Orchestrator = Orchestrator.get()
            orchestrator.specialized_agent_reply(sessionId, messageId, prompt, timestamp)

            return {"status": "Specialized response received"}, 200
        except Exception as e:
            log.error(f"  - Error in /specializedresponse: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @app.route('/sessions', methods=['GET'])
    def handle_sessions():
        log.info(f"HTTP [GET] /sessions received")
        try:
            sessions = database_repo.get_all_sessions()

            # We must serialize BSON types (like datetime) for the JSON response
            serialized_sessions = []
            for session in sessions:
                session['_id'] = str(session['_id'])  # Ensure _id is a string
                thumbnail = database_repo.get_session_thumbnail(session['_id'])
                session['thumbnail'] = thumbnail
                if 'created_at' in session and isinstance(session['created_at'], datetime.datetime):
                    session['created_at'] = session['created_at'].isoformat()
                serialized_sessions.append(session)

            return serialized_sessions, 200

        except Exception as e:
            log.error(f"  - Error in /sessions [GET]: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @app.route('/sessions/<string:session_id>/messages', methods=['GET'])
    def get_session_messages(session_id: str):
        """
        Gets all messages for a specific session.
        """
        log.info(f"HTTP [GET] /sessions/{session_id}/messages received")
        try:
            thumbnail = database_repo.get_session_thumbnail(session_id)
            if thumbnail is None:
                thumbnail = "Just another chat"
                log.error(f"  - No thumbnail for session {session_id}")

            messages = database_repo.get_messages_for_session(session_id)

            # Serialize datetime objects in messages
            serialized_messages = []
            for msg in messages:
                if 'timestamp' in msg and isinstance(msg['timestamp'], datetime.datetime):
                    msg['timestamp'] = msg['timestamp'].isoformat()
                msg['thumbnail'] = thumbnail
                serialized_messages.append(msg)

            return serialized_messages, 200

        except ValueError as ve:  # Raised by get_messages_for_session if not found
            log.warning(f"  - Error in /sessions/{session_id}/messages: {ve}")
            return {"status": f"Session {session_id} not found"}, 404
        except Exception as e:
            log.error(f"  - Error in /sessions/{session_id}/messages: {e}", exc_info=True)
            return {"status": "Error processing request"}, 500

    @socketio.on('connect')
    def handle_connect():
        print(f"Socket client connected: {request.sid}")  # Keep print for quick debug
        log.info(f"Socket client connected: {request.sid}")

    @socketio.on('prompt')
    def handle_prompt(data):
        print(f"Prompt event received from {request.sid}")

        if (old_session := data.get('sessionId')) != None:
            if not database_repo.get_session_thumbnail(data.get('sessionId')):
                log.error(f"  - Session {data.get('sessionId')} does not exist.")
                emit('error',
                     {'message': "Invalid sessionId provided.", 'conversationId': data.get('sessionId'),
                      'messageId': None})
                return

        sessionId = request.sid if old_session is None else old_session
        messageId = uuid.uuid4().hex
        log.info(f"Socket '@prompt' event from client: {sessionId}")

        if not isinstance(data, dict) or 'prompt' not in data:
            log.error(f"  - Invalid payload from {sessionId}. Expected dict with 'prompt', got: {data}")
            emit('error',
                 {'message': "Invalid request: 'prompt' key missing", 'conversationId': sessionId,
                  'messageId': messageId})
            return

        prompt_text = data['prompt']

        attachments_info_list = data.get('attachments')
        attachment_object_names: List[str] = []

        print(f"Prompt text: {prompt_text[:50]}...")
        log.info(f"  - Prompt: {prompt_text[:50]}...")

        def send_progress_update(stage: 'WaitingStage', message: str):
            """Callback to send progress updates to the client."""
            log.info(f"  - Sending 'progress' to {sessionId}: {stage.name} - {message}")
            try:
                socketio.emit('progress',
                              {'message': message, 'stage': stage.name, 'conversationId': sessionId,
                               'messageId': messageId},
                              room=sessionId)
            except Exception as e:
                log.error(f"  - Failed to emit progress update to {sessionId}: {e}")

        try:
            if attachments_info_list and isinstance(attachments_info_list, list):
                file_count = len(attachments_info_list)
                log.info(f"  - Received {file_count} attachment(s).")
                send_progress_update(WaitingStage.WAITING_GLOBAL, f"Uploading {file_count} attachment(s)...")

                minio_service = minio

                for i, attachment_info in enumerate(attachments_info_list):
                    filename = attachment_info.get('filename', f'untitled_{i + 1}')
                    log.info(f"  - Processing attachment {i + 1}/{file_count}: {filename}")

                    try:
                        # 2. Decode the file data.
                        header, encoded_data = attachment_info['data'].split(',', 1)
                        file_bytes = base64.b64decode(encoded_data)
                        content_type = attachment_info.get('content_type', 'application/octet-stream')

                    except (ValueError, TypeError, base64.binascii.Error) as e:
                        log.error(f"  - Invalid Base64 data received for {filename}: {e}")
                        emit('error',
                             {'message': f"Invalid file encoding for {filename}.", 'conversationId': sessionId,
                              'messageId': messageId})
                        return

                    new_minio_name = minio_service.upload_file(
                        file_data=file_bytes,
                        original_filename=filename,
                        content_type=content_type
                    )
                    log.info(f"  - Attachment {filename} uploaded to MinIO as: {new_minio_name}")
                    attachment_object_names.append(new_minio_name)  # Add to list

                log.info(f"  - All {file_count} attachments uploaded.")
                send_progress_update(WaitingStage.WAITING_GLOBAL, "Attachment processing complete.")

            orchestrator = Orchestrator.get()
            result_tuple = orchestrator.ask_system(
                sessionId,
                prompt_text,
                send_progress_update,
                attachment_object_names
            )

            r_sessionId, r_messageId, r_message, thumbnail, timestamp = result_tuple

            log.info(f"  - Sending 'result' to {sessionId}: {r_message[:50]}...")
            emit('result',
                 {'message': r_message, 'conversationId': r_sessionId, 'messageId': r_messageId,
                  "thumbnail": thumbnail, "timestamp": timestamp})

        except Exception as e:
            log.error(f"  - Exception processing prompt for {sessionId}: {e}", exc_info=True)
            try:
                database_repo.add_error_message_to_session(
                    sessionId,
                    messageId,
                    prompt_text,
                    str(e),
                    attachment_object_names
                )
            except Exception as db_e:
                log.error(f"  - Failed to log error message to database for {sessionId}: {db_e}", exc_info=True)
            emit('error', {'message': str(e), 'conversationId': sessionId, 'messageId': messageId})
            return

    @socketio.on('disconnect')
    def handle_disconnect():
        log.info(f"Socket client disconnected: {request.sid}")