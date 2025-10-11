from logging import Logger
from typing import List
from ..SiteHandlers import SiteHandler

class Scrapper:
    def __init__(self, logger: Logger):
        self._logger = logger
        self._handlers: List[SiteHandler] = []

    def add_handler(self, handler: SiteHandler):
        self._logger.info(f"Registering handler for {handler.website_url}")
        self._handlers.append(handler)

    def start(self):
        self._logger.info("Starting scrapper...")
        for handler in self._handlers:
            handler.start()
            self._logger.info(f"Handler for {handler.website_url} finished, found {len(handler.issues)} issues")

    def stop(self):
        self._logger.info("Stopping scrapper...")
        for handler in self._handlers:
            handler.stop()
            self._logger.info(f"Handler for {handler.website_url} stopped")