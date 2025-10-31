from logging import Logger
from typing import List
import html2text

from bs4 import BeautifulSoup
from typing_extensions import override

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.SiteHandlers.SiteHandler import SiteHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue, IssueType
from selenium.webdriver.remote.webdriver import WebDriver

class MarcHandler(SiteHandler):

    WEBSITE_URL = "https://marc.koha.keep.pt/?lang=pt_PT"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True):
        super().__init__(self.WEBSITE_URL, logger, output_handler, headless=headless)
        self._logger = logger

        self.html2text = html2text.HTML2Text()
        self.html2text.ignore_links = True
        self.html2text.ignore_images = True
        self._output_handler.set_engine(self.html2text)

    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        """
        Parses a documentation page for a single MARC field, creating one issue per page.
        The title is constructed from the field's number and name, and the answer
        is composed of all the descriptive content sections within the main container.
        """
        found_issues = []

        field_container = main_content.select_one('div#field-container')
        if not field_container:
            self._logger.debug("Could not find the main field container (div#field-container).")
            return []

        url = self.driver.current_url

        date = ""

        field_title_element = field_container.select_one('h4.field-title')
        field_name_element = field_container.select_one('h2.field-name')

        if not field_title_element or not field_name_element:
            self._logger.debug("Could not find the field title or name elements within the container.")
            return []

        field_title = field_title_element.get_text(strip=True)
        field_name = field_name_element.get_text(strip=True)
        hierarchical_title = f"{field_title} - {field_name}"
        question = hierarchical_title

        answer_elements = field_container.select('.small-section, .field-section')
        answer_parts = [elem.get_text(separator=" ", strip=True) for elem in answer_elements]
        answer = " ".join(answer_parts).strip()

        if not answer:
            self._logger.debug(f"Found a title ('{hierarchical_title}') but no answer content; skipping.")
            return []

        # 6. Create the FormattedIssue object with the extracted data.
        issue = FormattedIssue(
            title=hierarchical_title,
            url=url,
            question=question,
            answer=answer,
            date=date,
            type=IssueType.DOCUMENTATION
        )
        found_issues.append(issue)

        return found_issues


    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        return True

    @override
    def load_extra_links(self, soup: BeautifulSoup) -> bool:
        return False
