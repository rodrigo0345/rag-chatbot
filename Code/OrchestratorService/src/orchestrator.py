import uuid
from concurrent.futures import ThreadPoolExecutor  # Standard import
from enum import Enum
from typing import Tuple, Optional, Dict, Callable
from time import sleep
import requests
import datetime
from threading import RLock, Event  # Import Event
import logging

log = logging.getLogger(__name__)

class Singleton(type):
    _instances = {}
    _lock = RLock()

    def __call__(cls, *args, **kwargs):
        with cls._lock:
            if cls not in cls._instances:
                cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]


class WaitingStage(Enum):
    WAITING_GLOBAL = 1
    WAITING_SPECIALIZED = 2
    READY = 3
    FAILED = 4


class _SessionState:
    def __init__(self, original_prompt: str, message_id: str,
                 progress_callback: Optional[Callable[[WaitingStage, str], None]] = None):
        self.stage: WaitingStage = WaitingStage.WAITING_GLOBAL
        self.prompt: str = original_prompt
        self.message_id: str = message_id
        self.completion_event: Event = Event()
        self.thumbnail: str = "No thumbnail"
        self.attachments: list[str] = []
        self.result: Optional[Tuple[str, str, str, str, str]] = None
        self.error: Optional[Exception] = None
        self.progress_callback: Optional[Callable[[WaitingStage, str], None]] = progress_callback

class Orchestrator(metaclass=Singleton):

    def __init__(self, global_agent_url: str, koha_agent_url: str, redmine_agent_url: str, db_connection_string: str):
        # This lock protects the self.sessions dictionary itself (add/remove)
        self.sessions_lock = RLock()
        self.sessions: Dict[str, _SessionState] = {}

        self.global_agent_url = global_agent_url
        self.koha_agent_url = koha_agent_url
        self.redmine_agent_url = redmine_agent_url
        self.connection_string = db_connection_string  # Note: This is unused in the provided code
        log.info(f"Connections: GlobalAgent={global_agent_url}, KohaAgent={koha_agent_url}, RedmineAgent={redmine_agent_url}")

        self.thread_pool = ThreadPoolExecutor(max_workers=10)
        self.timeout = 10000  # seconds
        self.session_timeout = 60.0 * 5 # 5min

    def ask_system(self, sessionId: str, prompt: str,
                   progress_callback: Optional[Callable[[WaitingStage, str], None]] = None, filenames: Optional[list[str]] = None) -> Tuple[str, str, str, str]:

        message_id = str(uuid.uuid4())
        session_state = _SessionState(
            original_prompt=prompt,
            message_id=message_id,
            progress_callback=progress_callback)
            
        # Set the attachments if provided  #TODO: check if this is correct
        if filenames:
            session_state.attachments = filenames

        with self.sessions_lock:
            if sessionId in self.sessions:
                raise RuntimeError(f"Session {sessionId} is already in waiting.")
            self.sessions[sessionId] = session_state

        if session_state.progress_callback:
            try:
                session_state.progress_callback(session_state.stage, "Request received, queueing for global agent...")
            except Exception as e:
                log.error(f"Error in initial progress_callback for {sessionId}: {e}")

        try:
            self.thread_pool.submit(self._ask_global_agent, sessionId, session_state)
            completed_in_time = session_state.completion_event.wait(timeout=self.session_timeout)

            if not completed_in_time:
                timeout_error = TimeoutError(f"Request processing exceeded {self.session_timeout} seconds.")
                session_state.stage = WaitingStage.FAILED
                session_state.error = timeout_error
                log.warning(f"Session {sessionId} timed out.")
                raise timeout_error

            if session_state.error:
                raise session_state.error

            if session_state.stage == WaitingStage.READY and session_state.result:
                return session_state.result
            else:
                raise RuntimeError(f"Session {sessionId} ended in an unexpected state.")

        finally:
            with self.sessions_lock:
                if sessionId in self.sessions:
                    del self.sessions[sessionId]

    def _safe_session_get(self, sessionId: str) -> Optional[_SessionState]:
        """Helper to safely get a session."""
        with self.sessions_lock:
            return self.sessions.get(sessionId)

    def _fail_session(self, session_state: _SessionState, error: Exception):
        """Helper to mark a session as failed and notify the waiting thread."""
        session_state.stage = WaitingStage.FAILED
        session_state.error = error

        if session_state.progress_callback:
            try:
                session_state.progress_callback(session_state.stage, f"Processing failed: {str(error)}")
            except Exception as e:
                log.error(f"Error in _fail_session progress_callback for {session_state.message_id}: {e}")

        session_state.completion_event.set()

    def _ask_global_agent(self, sessionId: str, session_state: _SessionState):
        try:
            log.info(f"Asking global agent for session {sessionId} (msg: {session_state.message_id})...")
            response = requests.post(
                self.global_agent_url,
                json={
                    "prompt": session_state.prompt,
                    "session_id": sessionId,
                    "conversation_id": sessionId,
                    "message_id": session_state.message_id,  # Use message_id from state
                },
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(f"Global agent request failed with status {response.status_code}: {response.text}")

            if session_state.progress_callback:
                try:
                    session_state.progress_callback(session_state.stage,
                                                    "Waiting for global agent to analyze request...")
                except Exception as e:
                    log.error(f"Error in _ask_global_agent progress_callback for {sessionId}: {e}")

            # If successful, we just wait for the callback to global_agent_reply

        except Exception as e:
            # If any error occurs (timeout, connection error, etc.)
            log.info(f"Error in _ask_global_agent for {sessionId}: {e}")
            self._fail_session(session_state, e)

    def global_agent_reply(self, sessionId: str, agent: str, prompt: str, thumbnail: str):
        session_state = self._safe_session_get(sessionId)
        if not session_state:
            log.warning(f"WARN: Received global_agent_reply for unknown/completed session: {sessionId}")
            return

        log.info(f"Global agent replied, forwarding to specialized agent: {agent}")
        session_state.stage = WaitingStage.WAITING_SPECIALIZED
        session_state.prompt = prompt  # Update prompt for the specialized agent
        session_state.thumbnail = thumbnail


        if session_state.progress_callback:
            try:
                session_state.progress_callback(session_state.stage, f"Global agent identified next step: '{agent}'. Contacting agent...")
            except Exception as e:
                log.error(f"Error in global_agent_reply progress_callback for {sessionId}: {e}")

        self.thread_pool.submit(self._ask_specialized_agent, sessionId, session_state, agent)

    def _ask_specialized_agent(self, sessionId: str, session_state: _SessionState, agent: str):
        try:
            log.info(f"Asking specialized agent: {agent} for session {sessionId} (msg: {session_state.message_id})")
            agent_url = None
            if agent.lower() == "koha":
                agent_url = self.koha_agent_url
            elif agent.lower() == "redmine":
                agent_url = self.redmine_agent_url
            else:
                raise RuntimeError(f"Unknown specialized agent: {agent}")

            curr_timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
            response = requests.post(
                agent_url,
                json={
                    "prompt": session_state.prompt,
                    "session_id": sessionId,
                    "message_id": session_state.message_id,
                    "attachments": session_state.attachments,
                    "timestamp": curr_timestamp
                },
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Specialized agent request failed with status {response.status_code}: {response.text}")

            if session_state.progress_callback:
                try:
                    session_state.progress_callback(session_state.stage,
                                                    f"A aguardar que o agente {agent} processe o pedido…")
                except Exception as e:
                    log.error(f"Error in _ask_specialized_agent progress_callback for {sessionId}: {e}")

            # If successful, we wait for the callback to specialized_agent_reply

        except Exception as e:
            log.error(f"Error in _ask_specialized_agent for {sessionId}: {e}")
            self._fail_session(session_state, e)

    def specialized_agent_reply(self, sessionId: str, messageId: str, response: str, timestamp: str):

        session_state = self._safe_session_get(sessionId)
        if not session_state:
            log.warning(f"WARN: Received specialized_agent_reply for unknown/completed session: {sessionId}")
            return

        log.info(f"Specialized agent replied, marking session as ready: {sessionId}")
        session_state.stage = WaitingStage.READY

        session_state.result = (sessionId, session_state.message_id, response, session_state.thumbnail, timestamp)

        session_state.completion_event.set()

    @staticmethod
    def get():
        instance = Singleton._instances.get(Orchestrator)
        if instance is None:
            raise RuntimeError("Orchestrator has not been initialized. "
                               "Call Orchestrator(...) with config arguments first.")
        return instance