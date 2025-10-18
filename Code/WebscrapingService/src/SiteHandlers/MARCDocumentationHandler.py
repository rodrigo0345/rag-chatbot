# MARCDocumentationHandler.py
"""
MARC Documentation Handler
Specialized SiteHandler for extracting structured MARC field data.
This handler discovers URLs to process by reading a local sitemap.xml file,
then formats its output as a FormattedIssue object with HTML tags
ready for processing by the existing PdfOutputHandler.
"""
import xml.etree.ElementTree as ET

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.SiteHandlers.SiteHandler import SiteHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue, IssueType
from selenium.webdriver.remote.webdriver import WebDriver

from logging import Logger
from typing import List, Optional
from datetime import datetime
from bs4 import BeautifulSoup, Tag
from typing_extensions import override

class MARCDocumentationHandler(SiteHandler):

    WEBSITE_URL = "https://marc.koha.keep.pt"
    PDF_OUTPUT_PREFIX = "documentation_marc_koha_"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True, sitemap_path: str = "marc_sitemap.xml"):
        """
        Initializes the handler.

        Args:
            logger: The logger instance.
            output_handler: The handler for processing output.
            headless: Whether to run the browser in headless mode.
            sitemap_path: The local file path to the sitemap.xml to be processed.
        """
        delay = 2.1
        
        super().__init__(
            website_url=self.WEBSITE_URL, 
            logger=logger, 
            output_handler=output_handler, 
            headless=headless, 
            output_prefix=self.PDF_OUTPUT_PREFIX,
            delay=delay
        )
        
        self._logger = logger
        
        # Load URLs from the specified local sitemap file
        self.load_urls_from_sitemap(sitemap_path)

    def load_urls_from_sitemap(self, sitemap_path: str):
        """
        Reads and parses a local sitemap.xml file, filters for MARC field URLs,
        and populates the internal URL queue.
        """
        self._logger.info(f"Attempting to load URLs from local sitemap file: {sitemap_path}")
        try:
            with open(sitemap_path, 'r', encoding='utf-8') as f:
                sitemap_content = f.read()

            # Define the XML namespace
            namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
            
            root = ET.fromstring(sitemap_content)
            
            urls_found = 0
            for url_element in root.findall('ns:url', namespaces):
                loc_element = url_element.find('ns:loc', namespaces)
                if loc_element is not None:
                    url = loc_element.text
                    # Filter for the URLs we care about
                    if '/marc/unimarc/field/' in url:
                        # The base set_first_page method handles adding to queue and visited set
                        self.set_first_page(url) 
                        urls_found += 1
            
            if urls_found > 0:
                self._logger.info(f"Successfully loaded and queued {urls_found} MARC field URLs from '{sitemap_path}'.")
            else:
                self._logger.warning(f"Sitemap file '{sitemap_path}' parsed, but no relevant '/marc/unimarc/field/' URLs were found.")

        except FileNotFoundError:
            self._logger.error(f"Sitemap file not found at: '{sitemap_path}'. No URLs will be queued.")
        except ET.ParseError as e:
            self._logger.error(f"Failed to parse sitemap XML from '{sitemap_path}': {e}.")


    def _extract_field_content(self, field_div: Tag) -> Optional[FormattedIssue]:
        """
        Extracts structured data from a single <div class="field"> block and formats
        it into a FormattedIssue object compatible with the PdfOutputHandler.
        """
        field_title_tag = field_div.select_one('h4.field-title')
        field_name_tag = field_div.select_one('h2.field-name')

        current_url = self.driver.current_url if self.driver else self.WEBSITE_URL

        if not field_title_tag or not field_name_tag:
            self._logger.warning(f"Skipping malformed field block on URL: {current_url}")
            return None

        field_number = field_title_tag.get_text(strip=True).replace('Campo', '').strip()
        field_name = field_name_tag.get_text(strip=True)

        title = f"MARC Field {field_number}: {field_name}"
        question = f"Detailed structure for MARC Field {field_number} ({field_name})"

        occurrence_tag = field_div.select_one('.field-ocurrence')
        occurrence_text = occurrence_tag.get_text(strip=True) if occurrence_tag else "N/A"

        indicators_tag = field_div.select_one('#field-indicators-container')
        indicators_text = self._format_indicators_as_html(indicators_tag) if indicators_tag else "N/A"

        subfields_tag = field_div.select_one('#field-subfields-container')
        subfields_text = self._format_subfields_as_html(subfields_tag) if subfields_tag else "N/A"

        answer_parts = [
            f"<b>Ocorrência:</b> {occurrence_text}",
            f"<b>Indicadores:</b><br/>{indicators_text}",
            f"<b>Subcampos:</b><br/>{subfields_text}"
        ]
        full_answer = "<br/><br/>".join(answer_parts)

        current_date = datetime.now().strftime("%Y-%m-%d")

        return FormattedIssue(
            title=title,
            url=current_url,
            question=question,
            answer=full_answer,
            date=current_date,
            type=IssueType.MARC_FIELD
        )

    def _format_indicators_as_html(self, indicators_tag: Tag) -> str:
        """Formats the Indicators section into clean text with HTML line breaks."""
        content_spans = indicators_tag.select('span')
        lines = [span.get_text(strip=True) for span in content_spans if span.get_text(strip=True)]
        return '<br/>'.join(lines)

    def _format_subfields_as_html(self, subfields_tag: Tag) -> str:
        """Formats the Subfields table and notes into text with HTML tags."""
        output = []
        rows = subfields_tag.select('table.field-subfields tr.field-subfield')

        for row in rows:
            subfield_id_tag = row.select_one('.subfield-id')
            subfield_desc_tag = row.select_one('.subfield-description')

            if subfield_id_tag and subfield_desc_tag:
                subfield_id = subfield_id_tag.get_text(strip=True)
                desc_text = subfield_desc_tag.get_text(strip=True)

                output.append(f"&nbsp;&nbsp;- <b>{subfield_id}</b>: {desc_text}")

                notes_list = row.select_one('.subfield-notes')
                if notes_list:
                    notes = [li.get_text(strip=True) for li in notes_list.select('li.note')]
                    output.append(f"&nbsp;&nbsp;&nbsp;&nbsp;<i>Notes:</i>")
                    note_block = "<br/>&nbsp;&nbsp;&nbsp;&nbsp;".join(notes)
                    output.append(f"&nbsp;&nbsp;&nbsp;&nbsp;{note_block}")

        return '<br/>'.join(output)

    @override
    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        """
        Parses the page for all MARC field definitions and creates FormattedIssue objects.
        """
        found_issues = []
        field_container = main_content.select_one('div#field-container')
        if not field_container:
            return []

        field_blocks = field_container.find_all('div', class_='field')
        if not field_blocks:
            return []
            
        self._logger.info(f"Found {len(field_blocks)} MARC field definitions on the current page.")

        for field_div in field_blocks:
            issue = self._extract_field_content(field_div)
            if issue:
                found_issues.append(issue)

        return found_issues

    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        return True

    @override
    def load_extra_links(self, soup: BeautifulSoup) -> bool:
        return False
    
    @override
    def extract_new_links(self, soup: BeautifulSoup, base_url: str):
        pass