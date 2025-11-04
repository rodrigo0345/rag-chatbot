from logging import Logger
from typing import List

from bs4 import BeautifulSoup

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.SiteHandlers.SiteHandler import SiteHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.common.by import By

class RedmineIssuesHandler(SiteHandler):

    WEBSITE_URL = "https://www.redmine.org/issues"
    PDF_OUTPUT_PREFIX="issue_redmine_"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True):
        super().__init__(self.WEBSITE_URL, logger, output_handler, headless=headless)
        self._logger = logger

    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        return []

    def to_pdf(self):
        return

    # needs to be changed
    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        return True

    def load_extra_links(self, soup) -> bool:
        return False
