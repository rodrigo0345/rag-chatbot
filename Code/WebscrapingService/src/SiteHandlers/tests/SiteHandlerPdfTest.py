import unittest
from unittest.mock import MagicMock
import os
import traceback
import html2text
from fpdf import FPDF
from bs4 import BeautifulSoup
from ..SiteHandler import SiteHandler
from Code.WebscrapingService.src.OutputHandlers.OutputHandler import OutputHandler
from Code.WebscrapingService.src.OutputHandlers.PdfOutputHandler import PdfOutputHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue

class MockSiteHandler(SiteHandler):
    # Bypass heavy SiteHandler init (no Selenium)
    def __init__(self, website_url: str, logger, output_handler: OutputHandler):
        # initialize only the minimal state used by tests
        self._logger = logger
        self._website_url = website_url
        self._delay = 1.0
        self._num_scraper_threads = 1
        self._issues = []
        self._output_handler = output_handler

        import queue, threading
        self._url_queue = queue.Queue()
        self._found_issues = []
        self._issues_lock = threading.Lock()
        self._visited_urls = set()
        self._visited_urls_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._threads = []
        # driver is not used in these tests
        self.driver = None

    def find_issues(self, main_content: BeautifulSoup) -> list[FormattedIssue]:
        return []
    def is_page_fully_loaded(self, driver) -> bool:
        return True
    def load_extra_links(self, soup) -> bool:
        return False

class SiteHandlerPdfTest(unittest.TestCase):
    def setUp(self):
        self.logger = MagicMock()
        # create a PdfOutputHandler that writes to /tmp and uses html2text
        engine = html2text.HTML2Text()
        output_handler = PdfOutputHandler(tmp_dir="/tmp", logger=self.logger, engine=engine)
        self.handler = MockSiteHandler(website_url="http://example.com", logger=self.logger, output_handler=output_handler)

    def tearDown(self):
        for item in os.listdir("/tmp"):
            if item.startswith("issues_report_") and item.endswith(".pdf"):
                try:
                    os.remove(os.path.join("/tmp", item))
                except Exception:
                    pass

    def test_is_url_in_website(self):
        self.assertTrue(self.handler.is_url_in_website("http://example.com/page1"))
        self.assertFalse(self.handler.is_url_in_website("http://another-site.com"))

    def test_extract_new_links(self):
        html = """
        <html><body>
            <a href="/page1">Page 1</a>
            <a href="http://example.com/page2">Page 2</a>
            <a href="http://another-site.com">Another Site</a>
        </body></html>
        """
        soup = BeautifulSoup(html, "html.parser")
        base_url = "http://example.com"
        while not self.handler._url_queue.empty():
            self.handler._url_queue.get()
        self.handler._visited_urls.clear()
        self.handler.extract_new_links(soup, base_url)
        urls = []
        while not self.handler._url_queue.empty():
            urls.append(self.handler._url_queue.get())
        self.assertIn("http://example.com/page1", urls)
        self.assertIn("http://example.com/page2", urls)
        self.assertNotIn("http://another-site.com", urls)

    def test_pdf_generation_with_long_strings(self):
        long_string = "a" * 500
        issues = [
            FormattedIssue(
                title="This is a test issue with a very long title " + long_string,
                url="http://example.com/issue/" + long_string,
                date="2025-10-12",
                question="This is a question " + long_string,
                answer="This is an answer " + long_string,
            )
        ]
        try:
            # PdfOutputHandler.generate_report will be called by SiteHandler._output_handler
            self.handler._output_handler.generate_report(issues)
        except Exception as e:
            self.fail(f"generate_report failed with an exception: {e}\n{traceback.format_exc()}")
        pdf_files = [f for f in os.listdir("/tmp") if f.startswith("issues_report_") and f.endswith(".pdf")]
        self.assertTrue(len(pdf_files) > 0, "PDF file was not created")

    def test_pdf_character_rendering(self):
        font_preferences = [
            ("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ("Liberation", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")
        ]
        pdf = FPDF(orientation='P', unit='mm', format='A4')
        added = False
        font_family = 'Helvetica'
        for name, regular, bold in font_preferences:
            if os.path.exists(regular) and os.path.exists(bold):
                try:
                    pdf.add_font(name, '', regular)
                    pdf.add_font(name, 'B', bold)
                    font_family = name
                    added = True
                    break
                except Exception:
                    pass
        pdf.add_page()
        usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.set_font(font_family, size=12)
        chars = ['a', 'W', 'm', '-', '/', '—', '長']
        for ch in chars:
            try:
                pdf.multi_cell(usable_w, 6, ch, align='L')
            except Exception as e:
                self.fail(f"multi_cell failed for character '{ch}': {e}\n{traceback.format_exc()}")

if __name__ == '__main__':
    unittest.main()
