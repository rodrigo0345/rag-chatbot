import logging
from logging import Logger, getLogger
import signal
import sys

from Code.WebscrapingService.src.SiteHandlers import RedmineIssuesHandler, KohaDocumentationHandler
from .OutputHandlers import PdfOutputHandler
from .Scraper import Scrapper
from .SiteHandlers.KohaGithubIssuesHandler import KohaGithubIssuesHandler
from .SiteHandlers.MARCDocumentationHandler import MARCDocumentationHandler


class WebscrapingRunner:

    def __init__(self, args):
        pdf_path_dir = args.output_dir
        log_level = args.log_level.lower()
        website = args.website
        headless = args.headless

        log_format = '%(levelname)s:%(name)s:%(message)s'

        lvl = logging.INFO
        if log_level == 'debug':
            lvl = logging.DEBUG
        elif log_level == 'warning':
            lvl = logging.WARNING
        elif log_level == 'error':
            lvl = logging.ERROR

        logging.basicConfig(level=lvl, format=log_format)

        self.logger = getLogger("WebscrapingRunner")
        self._scraper = Scrapper(self.logger)

        output_handler = PdfOutputHandler(logger=self.logger, tmp_dir=pdf_path_dir)

        website_handler = None
        if website == 'redmine_issues':
            website_handler = RedmineIssuesHandler(self.logger, output_handler, headless)
        elif website == 'koha_github_issues':
            website_handler = KohaGithubIssuesHandler(self.logger, output_handler, headless)
        elif website == 'koha_docs':
            website_handler = KohaDocumentationHandler(self.logger, output_handler, headless)
        elif website == 'marc_docs':
            website_handler = MARCDocumentationHandler(self.logger, output_handler, headless)
        else:
            self.logger.error(f"Unknown website: {website}")
            sys.exit(1)

        self._scraper.add_handler(handler=website_handler)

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
