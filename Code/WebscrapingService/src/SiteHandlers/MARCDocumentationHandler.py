# MARCDocumentationHandler.py
"""
MARC Documentation Handler
Specialized SiteHandler for extracting structured MARC field data.
This handler discovers URLs to process by reading a local sitemap.xml file,
then formats its output as a FormattedIssue object with HTML tags
ready for processing by the existing PdfOutputHandler.
"""
import xml.etree.ElementTree as ET
import os
import html
import html2text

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

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True, sitemap_path: str = None):
        """
        Initializes the handler.

        Args:
            logger: The logger instance.
            output_handler: The handler for processing output.
            headless: Whether to run the browser in headless mode.
            sitemap_path: The local file path to the sitemap.xml to be processed.
                         If None, uses the default sitemap in the same directory as this file.
        """
        delay = 0
        
        # Store headless setting before parent init
        self._headless = headless
        self._driver_initialized = False
        
        # Track processed field numbers to avoid duplicates
        self._processed_fields = set()
        
        # Set default sitemap path relative to this file
        if sitemap_path is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            sitemap_path = os.path.join(current_dir, "marc_sitemap.xml")
        
        super().__init__(
            website_url=self.WEBSITE_URL, 
            logger=logger, 
            output_handler=output_handler, 
            headless=headless, 
            output_prefix=self.PDF_OUTPUT_PREFIX,
            delay=delay
        )
        
        self._logger = logger
        
        # Initialize html2text engine for PDF output handler
        self.html2text = html2text.HTML2Text()
        self.html2text.ignore_links = True
        self.html2text.ignore_images = True
        self._output_handler.set_engine(self.html2text)
        
        # Load URLs from the specified local sitemap file
        self.load_urls_from_sitemap(sitemap_path)

    @override
    def _initialize_driver(self):
        """Override to defer driver initialization until needed."""
        if not self._driver_initialized:
            super()._initialize_driver()
            self._driver_initialized = True

    def _ensure_driver(self):
        """Ensure driver is initialized before use."""
        if not self._driver_initialized:
            self._initialize_driver()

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

        current_url = self.driver.current_url if self._driver_initialized and self.driver else self.WEBSITE_URL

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
        indicators_text = self._format_indicators_as_text(indicators_tag) if indicators_tag else "N/A"

        subfields_tag = field_div.select_one('#field-subfields-container')
        subfields_text = self._format_subfields_as_text(subfields_tag) if subfields_tag else "N/A"

        answer_parts = [
            f"Ocorrência: {occurrence_text}",
            f"\nIndicadores:\n{indicators_text}",
            f"\nSubcampos:\n{subfields_text}"
        ]
        full_answer = "\n".join(answer_parts)

        current_date = datetime.now().strftime("%Y-%m-%d")

        # Store field_number for use in PDF filename
        issue = FormattedIssue(
            title=title,
            url=current_url,
            question=question,
            answer=full_answer,
            date=current_date,
            type=IssueType.MARC_FIELD
        )
        
        # Add field_number as a custom attribute for PDF naming
        issue._marc_field_number = field_number
        
        return issue

    def _format_indicators_as_text(self, indicators_tag: Tag) -> str:
        """Formats the Indicators section into clean text."""
        content_spans = indicators_tag.select('span')
        lines = [span.get_text(strip=True) for span in content_spans if span.get_text(strip=True)]
        return '\n'.join(lines)

    def _format_subfields_as_text(self, subfields_tag: Tag) -> str:
        """Formats the Subfields table and notes into plain text."""
        output = []
        rows = subfields_tag.select('table.field-subfields tr.field-subfield')

        for row in rows:
            subfield_id_tag = row.select_one('.subfield-id')
            subfield_desc_tag = row.select_one('.subfield-description')

            if subfield_id_tag and subfield_desc_tag:
                subfield_id = subfield_id_tag.get_text(strip=True)
                desc_text = subfield_desc_tag.get_text(strip=True)

                output.append(f"  - {subfield_id}: {desc_text}")

                notes_list = row.select_one('.subfield-notes')
                if notes_list:
                    notes = [li.get_text(strip=True) for li in notes_list.select('li.note')]
                    if notes:
                        output.append(f"    Notes:")
                        for note in notes:
                            output.append(f"    - {note}")

        return '\n'.join(output)

    @override
    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        """
        Parses the page for all MARC field definitions and creates FormattedIssue objects.
        Immediately generates PDF for each issue to ensure individual files.
        Returns empty list since PDFs are already generated.
        """
        field_container = main_content.select_one('div#field-container')
        if not field_container:
            self._logger.warning(f"No field container found on page: {self.driver.current_url if self._driver_initialized else 'unknown'}")
            return []

        field_blocks = field_container.find_all('div', class_='field')
        if not field_blocks:
            self._logger.warning(f"No field blocks found on page: {self.driver.current_url if self._driver_initialized else 'unknown'}")
            return []
            
        self._logger.info(f"Found {len(field_blocks)} MARC field definition(s) on the current page.")

        for field_div in field_blocks:
            issue = self._extract_field_content(field_div)
            if issue:
                # Use the MARC field number in the filename
                field_number = getattr(issue, '_marc_field_number', 'unknown')
                
                # Skip if we've already processed this field number
                if field_number in self._processed_fields:
                    self._logger.warning(f"Skipping duplicate MARC field {field_number}")
                    continue
                
                # Mark as processed
                self._processed_fields.add(field_number)
                
                unique_prefix = f"{self._output_prefix}{field_number}_"
                
                # Generate PDF immediately for this single issue with field-specific prefix
                self._output_handler.generate_report([issue], unique_prefix)
                self._logger.info(f"Generated PDF for MARC field {field_number}: {issue.title}")

        # Return empty list because we've already generated all PDFs
        # This prevents the parent class from processing issues again in batches
        return []

    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        return True

    @override
    def load_extra_links(self, soup: BeautifulSoup) -> bool:
        return False
    
    @override
    def extract_new_links(self, soup: BeautifulSoup, base_url: str):
        pass