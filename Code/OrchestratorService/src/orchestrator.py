import uuid
from concurrent.futures.thread import ThreadPoolExecutor
from enum import EnumType
from typing import Tuple

import requests
from threading import RLock
from enum import Enum

class Singleton(type):
    _instances = {}
    _lock = RLock()  # Added a lock for thread-safe singleton instantiation

    def __call__(cls, *args, **kwargs):
        with cls._lock:
            if cls not in cls._instances:
                cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]

class WaitingStage(Enum):
    WAITING_GLOBAL = 1
    WAITING_SPECIALIZED = 2
    READY = 3

class Orchestrator(metaclass=Singleton):

    def __init__(self, global_agent_url: str, koha_agent_url: str, redmine_agent_url: str, db_connection_string: str):
        self.waiting_queue = set()

        self.waiting_lock = RLock()
        self.waiting: dict[str, WaitingStage] = {}

        self.ready_stage_lock = RLock()
        self.ready_stage: dict[str, Tuple[str, str, str]] = {}

        self.global_agent_url = global_agent_url
        self.koha_agent_url = koha_agent_url
        self.redmine_agent_url = redmine_agent_url
        self.connection_string = db_connection_string

        self.thread_pool = ThreadPoolExecutor(max_workers=10)

    def ask_system(self, sessionId: str, prompt: str, messageId: str) -> Tuple[str, str, str]:
        waiting_id = uuid.uuid4().hex
        self.waiting_queue.add(waiting_id)

        with self.waiting_lock:
            # check if sessionId is already in waiting
            if sessionId in self.waiting:
                raise RuntimeError(f"Session {sessionId} is already in waiting.")

            self.waiting[sessionId] = WaitingStage.WAITING_GLOBAL

        self.thread_pool.submit(self._ask_global_agent, prompt, sessionId)
        # wait for ready or deleted state, if deleted return error

        while True:
            with self.waiting_lock:
                if sessionId not in self.waiting:
                    raise RuntimeError(f"Session {sessionId} has been removed from waiting.")

                stage = self.waiting[sessionId]

            if stage == WaitingStage.READY:
                if sessionId in self.ready_stage:
                    with self.ready_stage_lock:
                        result = self.ready_stage[sessionId]
                        del self.ready_stage[sessionId]
                    with self.waiting_lock:
                        del self.waiting[sessionId]
                    return result

    def _ask_global_agent(self, prompt, sessionId):
        response = requests.post(self.global_agent_url, json={"prompt": prompt, "sessionId": sessionId})
        if response.status_code != 200:
            with self.waiting_lock:
                if sessionId in self.waiting:
                    del self.waiting[sessionId]
            raise RuntimeError(f"Global agent request failed with status {response.status_code}: {response.text}")

    def global_agent_reply(self, sessionId: str, agent: str, prompt: str):
        with self.waiting_lock:
            if sessionId not in self.waiting:
                raise RuntimeError(f"Session {sessionId} is not in waiting.")

            self.waiting[sessionId] = WaitingStage.WAITING_SPECIALIZED

        self.thread_pool.submit(self._ask_specialized_agent, prompt, sessionId, agent)

    def _ask_specialized_agent(self, prompt, sessionId, agent: str):
        agent_url = None
        if agent.lower() == "koha":
            agent_url = self.koha_agent_url
        elif agent.lower() == "redmine":
            agent_url = self.redmine_agent_url
        else:
            raise RuntimeError(f"Unknown specialized agent: {agent}")

        response = requests.post(agent_url, json={"prompt": prompt, "sessionId": sessionId})

        if response.status_code != 200:
            with self.waiting_lock:
                if sessionId in self.waiting:
                    del self.waiting[sessionId]
            raise RuntimeError(f"Specialized agent request failed with status {response.status_code}: {response.text}")

        with self.waiting_lock:
            self.waiting[sessionId] = WaitingStage.WAITING_SPECIALIZED

    def specialized_agent_reply(self, sessionId: str, messageId: str, response: str):
        with self.waiting_lock:
            if sessionId not in self.waiting:
                raise RuntimeError(f"Session {sessionId} is not in waiting.")

            self.waiting[sessionId] = WaitingStage.READY

        with self.ready_stage_lock:
            self.ready_stage[sessionId] = (sessionId, messageId, response)

    @staticmethod
    def get():
        instance = Singleton._instances.get(Orchestrator)
        if instance is None:
            raise RuntimeError("Orchestrator has not been initialized. "
                               "Call Orchestrator(...) with config arguments first.")
        return instance