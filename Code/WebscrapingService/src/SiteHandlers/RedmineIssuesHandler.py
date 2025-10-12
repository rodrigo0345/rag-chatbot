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

    def __init__(self, logger: Logger, output_handler: OutputHandler):
        super().__init__(self.WEBSITE_URL, logger, output_handler)
        self._logger = logger

    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        pass

    def to_pdf(self):
        pass
    
    # needs to be changed
    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        try:
            combined_selector = "ul.issuable-list, h1[data-testid='work-item-title']"
            driver.find_element(By.CSS_SELECTOR, combined_selector)
            return True
        except:
            return False
