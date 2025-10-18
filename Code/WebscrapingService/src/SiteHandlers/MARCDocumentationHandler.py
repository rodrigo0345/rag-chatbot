# MARCDocumentationHandler.py
"""
MARC Documentation Handler
Specialized SiteHandler for extracting structured MARC field data.
This handler formats its output as a FormattedIssue object with HTML tags
in the 'answer' field, ready for processing by the existing PdfOutputHandler.
"""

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
    WEBSITE_ENTRY_POINT = "https://marc.koha.keep.pt/?lang=pt_PT"
    PDF_OUTPUT_PREFIX = "documentation_marc_koha_"

    def __init__(self, logger: Logger, output_handler: OutputHandler, headless: bool = True):
        super().__init__(self.WEBSITE_URL, logger, output_handler, headless=headless, output_prefix=self.PDF_OUTPUT_PREFIX, delay_between_requests=15)
        self.set_first_page(self.WEBSITE_ENTRY_POINT)
        self._logger = logger
        # No html2text setup needed here, as we are manually building the output string with HTML tags.
        # The PdfOutputHandler has its own engine instance.

    def _extract_field_content(self, field_div: Tag) -> Optional[FormattedIssue]:
        """
        Extracts structured data from a single <div class="field"> block and formats
        it into a FormattedIssue object compatible with the PdfOutputHandler.
        """
        field_title_tag = field_div.select_one('h4.field-title')
        field_name_tag = field_div.select_one('h2.field-name')

        current_url = self.driver.current_url if self.driver else self.WEBSITE_ENTRY_POINT

        if not field_title_tag or not field_name_tag:
            self._logger.warning(f"Skipping malformed field block on URL: {current_url}")
            return None

        field_number = field_title_tag.get_text(strip=True).replace('Campo', '').strip()
        field_name = field_name_tag.get_text(strip=True)

        # 1. Build the main title for the PDF index
        title = f"MARC Field {field_number}: {field_name}"
        
        # 2. Create a descriptive question
        question = f"Detailed structure for MARC Field {field_number} ({field_name})"

        # 3. Extract content for the 'answer' field
        occurrence_tag = field_div.select_one('.field-ocurrence')
        occurrence_text = occurrence_tag.get_text(strip=True) if occurrence_tag else "N/A"

        indicators_tag = field_div.select_one('#field-indicators-container')
        indicators_text = self._format_indicators_as_html(indicators_tag) if indicators_tag else "N/A"

        subfields_tag = field_div.select_one('#field-subfields-container')
        subfields_text = self._format_subfields_as_html(subfields_tag) if subfields_tag else "N/A"

        # 4. Assemble the 'answer' using HTML tags for ReportLab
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
            type=IssueType.MARC_FIELD # Assuming you have this Enum value
        )

    def _format_indicators_as_html(self, indicators_tag: Tag) -> str:
        """Formats the Indicators section into clean text with HTML line breaks."""
        content_spans = indicators_tag.select('span')
        lines = [span.get_text(strip=True) for span in content_spans if span.get_text(strip=True)]
        # Use HTML line breaks for ReportLab's Paragraph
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

                # Use HTML tags for formatting: <b> for bold, &nbsp; for indentation
                output.append(f"&nbsp;&nbsp;- <b>{subfield_id}</b>: {desc_text}")

                notes_list = row.select_one('.subfield-notes')
                if notes_list:
                    notes = [li.get_text(strip=True) for li in notes_list.select('li.note')]
                    # Use <i> for italics and more indentation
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
            self._logger.debug("Could not find the main MARC field container (div#field-container).")
            return []

        field_blocks = field_container.find_all('div', class_='field')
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