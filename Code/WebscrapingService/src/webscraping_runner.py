from logging import Logger
import signal
import sys

from Code.WebscrapingService.src.SiteHandlers import RedmineIssuesHandler
from .Scraper import Scrapper
from .SiteHandlers.KohaGithubIssuesHandler import KohaGithubIssuesHandler


class WebscrapingRunner:

    def __init__(self, lvl: int):
        self.logger = Logger("WebscrapingRunner")
        self.logger.setLevel(lvl)
        self._scraper = Scrapper(self.logger)

        # redmine_issues_handler = RedmineIssuesHandler(self.logger)
        koha_gitbub_issues_handler = KohaGithubIssuesHandler(self.logger)
        self._scraper.add_handler(koha_gitbub_issues_handler)

        self.logger.info("Initializing WebscrapingRunner")

        # Register signal handler for graceful shutdown
        signal.signal(signal.SIGINT, self._handle_sigint)

    def _handle_sigint(self, signum, frame):
        self.logger.info("SIGINT received. Stopping scraper...")
        self._scraper.stop()
        sys.exit(0)

    def run(self):
        self.logger.info("Running web scraping tasks...")
        self._scraper.start()
