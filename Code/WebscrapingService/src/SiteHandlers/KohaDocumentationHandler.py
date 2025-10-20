from logging import Logger
from typing import List
import html2text

from bs4 import BeautifulSoup
from typing_extensions import override

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.SiteHandlers.SiteHandler import SiteHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue, IssueType
from selenium.webdriver.remote.webdriver import WebDriver

class KohaDocumentationHandler(SiteHandler):

    WEBSITE_URL = "https://koha-community.org"
    WEBSITE_ENTRY_POINT = "https://koha-community.org/documentation/"
    PDF_OUTPUT_PREFIX="documentation_koha_"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True):
        super().__init__(self.WEBSITE_URL, logger, output_handler, headless=headless, output_prefix=self.PDF_OUTPUT_PREFIX)
        self.set_first_page(self.WEBSITE_ENTRY_POINT)
        self._logger = logger
        self._has_switched_to_closed = False

        self.html2text = html2text.HTML2Text()
        self.html2text.ignore_links = True
        self.html2text.ignore_images = True
        self._output_handler.set_engine(self.html2text)

    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        """
        Parses a documentation page, creating an 'issue' only for the lowest-level
        ("leaf") sections. A section is considered a leaf if it does not contain
        any sub-headers. Titles are built hierarchically.
        """
        found_issues = []

        article_body = main_content.select_one('div[role="main"]')
        if not article_body:
            # Changed to debug to be less noisy if some pages don't have this structure
            self._logger.debug("Could not find the main article body (div[role='main']).")
            return []

        url = self.driver.current_url

        # Use the new :-soup-contains selector to avoid the FutureWarning
        date_element = main_content.select_one('footer p:-soup-contains("Last updated on")')
        date_text = date_element.get_text() if date_element else ""
        date = date_text.replace("Last updated on", "").replace(".", "").strip()

        section_headers = article_body.find_all(['h1', 'h2', 'h3', 'h4'])
        context_titles = {'h1': '', 'h2': '', 'h3': '', 'h4': ''}

        for i, header in enumerate(section_headers):
            header_tag = header.name
            header_level = int(header_tag[1])

            current_title_text = header.get_text(strip=True).replace('', '').strip()
            context_titles[header_tag] = current_title_text

            for level in range(header_level + 1, 5):
                context_titles[f'h{level}'] = ''

            is_leaf_node = True
            if i + 1 < len(section_headers):
                next_header = section_headers[i + 1]
                next_header_level = int(next_header.name[1])
                if next_header_level > header_level:
                    is_leaf_node = False

            if not is_leaf_node:
                continue

            title_parts = [context_titles[f'h{level}'] for level in range(1, header_level + 1) if
                           context_titles[f'h{level}']]
            hierarchical_title = " > ".join(title_parts)
            question = hierarchical_title

            answer_parts = []
            for sibling in header.find_next_siblings():
                if sibling.name and sibling.name in ['h1', 'h2', 'h3', 'h4']:
                    break

                # --- KEY CHANGE: Use .get_text() instead of html2text ---
                # This is far more robust and avoids the parser crash.
                # `separator=' '` ensures words from different tags have a space between them.
                answer_parts.append(sibling.get_text(separator=" ", strip=True))

            answer = " ".join(answer_parts).strip()
            if not answer:
                continue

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

    @override
    def is_url_in_website(self, url: str) -> bool:
        # only accepts en or pt
        required_txt = ["/en/", "/pt/"]
        contains = True
        for txt in required_txt:
            if url.find(txt) == -1:
                contains = False
                break
        return contains

    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        return True

    @override
    def load_extra_links(self, soup: BeautifulSoup) -> bool:
        return False
