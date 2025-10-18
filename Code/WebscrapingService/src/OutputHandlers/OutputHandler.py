from typing import Optional, Any
from abc import ABC, abstractmethod
from logging import Logger
from typing import List

from ..Types.FormatedIssue import FormattedIssue

class OutputHandler(ABC):
    def __init__(self, tmp_dir: str, logger: Logger, engine: Optional[Any] = None):
        self._tmp_dir = tmp_dir
        self._logger = logger
        self._engine = engine
        self._logger.info(f"Output set to save on {self._tmp_dir}")

    def set_engine(self, engine: Any):
        self._engine = engine

    @abstractmethod
    def generate_report(self, issues_to_process: List[FormattedIssue], prefix: str):
        pass


