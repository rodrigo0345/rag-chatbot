from logging import Logger
from typing import List

from bs4 import BeautifulSoup, Tag
from selenium.common import NoSuchElementException
from typing_extensions import override

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.SiteHandlers.SiteHandler import SiteHandler
from Code.WebscrapingService.src.Types import IssueType
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.common.by import By

class KohaGithubIssuesHandler(SiteHandler):

    WEBSITE_URL = "https://gitlab.com/koha-community/kohadevbox/-/issues"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True):
        super().__init__(website_url=self.WEBSITE_URL, logger=logger, output_handler=output_handler, headless=headless)
        self._logger = logger
        self._has_switched_to_closed = False

    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        title_element = main_content.select_one('h1[data-testid="work-item-title"] span')
        title = title_element.get_text(strip=True) if title_element else "Title not found"

        url = self.driver.current_url

        date_element = main_content.select_one('span[data-testid="work-item-created"] time')
        date = date_element['datetime'] if date_element and 'datetime' in date_element.attrs else "Date not found"

        question_html_element = main_content.select_one('div[data-testid="work-item-description"]')
        question = ""
        if question_html_element:
            question = self.html2text.handle(str(question_html_element))

        # combine all comments and system notes to form a complete answer/history.
        answer_parts = []
        activity_elements = main_content.select('ul.notes.main-notes-list li.timeline-entry')

        for activity in activity_elements:
            activity_text = activity.get_text(separator=' ', strip=True)
            if activity_text:
                answer_parts.append(activity_text)

        answer = "\n---\n".join(answer_parts) if answer_parts else "No answer or activity found."

        issue = FormattedIssue(
            question=question.strip(),
            url=url,
            date=date,
            title=title,
            answer=answer.strip(),
            type=IssueType.BUG
        )

        return [issue]

    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        try:
            combined_selector = "ul.issuable-list, h1[data-testid='work-item-title']"
            driver.find_element(By.CSS_SELECTOR, combined_selector)
            return True
        except:
            return False

    @override
    def load_extra_links(self, soup: BeautifulSoup) -> bool:
        try:
            next_button_selector = "button.gl-button[data-testid='next-page-button']"
            next_button = self.driver.find_element(By.CSS_SELECTOR, next_button_selector)

            if next_button.is_enabled():
                self._logger.info("Found an active 'Next' button, clicking to paginate.")
                next_button.click()
                return True
            else:
                self._logger.info("'Next' button is disabled, proceeding to next step.")

        except NoSuchElementException:
            self._logger.info("No 'Next' button found, proceeding to next step.")
            pass

        if not self._has_switched_to_closed:
            try:
                closed_tab_selector = "span[data-testid='closed-issuables-tab']"
                closed_tab = self.driver.find_element(By.CSS_SELECTOR, closed_tab_selector)

                self._logger.info("End of current list. Switching to 'Closed' issues tab.")
                closed_tab.click()
                self._has_switched_to_closed = True
                return True
            except NoSuchElementException:
                self._logger.warning("Could not find the 'Closed' tab to switch to.")
                pass

        self._logger.info("No more issues to load on this site.")
        return False
