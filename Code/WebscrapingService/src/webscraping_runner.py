import logging
from logging import Logger
import signal
import sys

from Code.WebscrapingService.src.SiteHandlers import RedmineIssuesHandler, KohaDocumentationHandler
from .OutputHandlers import PdfOutputHandler
from .Scraper import Scrapper
from .SiteHandlers.KohaGithubIssuesHandler import KohaGithubIssuesHandler


class WebscrapingRunner:

    def __init__(self, lvl: int, pdf_path_dir: str):

        log_format = '%(levelname)s:%(name)s:%(message)s'
        logging.basicConfig(level=lvl, format=log_format)

        self.logger = Logger("WebscrapingRunner")

        self._scraper = Scrapper(self.logger)
        output_handler = PdfOutputHandler(logger=self.logger, tmp_dir=pdf_path_dir)
        koha_github_issues_handler = KohaDocumentationHandler(self.logger, output_handler)

        self._scraper.add_handler(handler=koha_github_issues_handler)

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
