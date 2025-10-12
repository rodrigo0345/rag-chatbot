from urllib.parse import urljoin
import logging
import time
import threading
import queue

import html2text
from logging import Logger
from typing import List
from abc import ABC, abstractmethod

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.remote.remote_connection import LOGGER

from ..OutputHandlers import OutputHandler
from ..Types.FormatedIssue import FormattedIssue


class SiteHandler(ABC):

    def __init__(
            self,
            website_url: str,
            logger: Logger,
            output_handler: OutputHandler,
            delay: float = 10.0,
            num_scraper_threads: int = 1,
            output_writer_delay: float = 20.0,
    ):
        self._logger = logger
        self._website_url = website_url
        self._delay = delay
        self._num_scraper_threads = num_scraper_threads
        self._issues: List[FormattedIssue] = []
        self._output_handler = output_handler
        self._output_writer_delay = output_writer_delay

        self._url_queue = queue.Queue()
        self._found_issues: List[FormattedIssue] = []
        self._issues_lock = threading.Lock()
        self._visited_urls: set[str] = set()
        self._visited_urls_lock = threading.Lock()

        self._stop_event = threading.Event()
        self._threads: List[threading.Thread] = []

        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--output=/dev/null")
        options.add_experimental_option('excludeSwitches', ['enable-logging'])

        logging.getLogger("requests").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)
        logging.getLogger('selenium').setLevel(logging.NOTSET)
        logging.getLogger('webdriver_manager').setLevel(logging.NOTSET)
        LOGGER.setLevel(logging.WARNING)

        self.driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()),
            options=options
        )
        self._logger.info("Selenium WebDriver initialized.")

    def set_first_page(self, new_url: str):
        self._url_queue.put(new_url)
        self._visited_urls.add(new_url)

    def start(self):
        self._logger.info(f"Starting scrape of {self._website_url} with {self._num_scraper_threads} scraper threads.")
        self._stop_event.clear()

        if self._url_queue.empty():
            self._url_queue.put(self._website_url)
            self._visited_urls.add(self._website_url)

        for i in range(self._num_scraper_threads):
            thread = threading.Thread(target=self._scraper_worker, name=f"Scraper-{i + 1}")
            thread.start()
            self._threads.append(thread)

        pdf_thread = threading.Thread(target=self._pdf_writer_worker, name="PDF-Writer")
        pdf_thread.start()
        self._threads.append(pdf_thread)

    def stop(self):
        self._logger.info("Stopping all scraping and worker threads...")
        self._stop_event.set()
        for thread in self._threads:
            thread.join()
        if self.driver:
            self.driver.quit()
        self._logger.info("All threads stopped and WebDriver shut down.")

    def _scraper_worker(self):
        while not self._stop_event.is_set():
            try:
                page_url = self._url_queue.get(timeout=1)
            except queue.Empty:
                continue

            if not self.request_url(page_url):
                self._url_queue.task_done()
                continue

            while not self._stop_event.is_set():
                try:
                    WebDriverWait(self.driver, self._delay).until(self.is_page_fully_loaded)
                except TimeoutException:
                    self._logger.warning(f"Timed out waiting for content on {self.driver.current_url}")
                    break

                body = self.driver.page_source
                soup = BeautifulSoup(body, 'html.parser')

                self.extract_new_links(soup, self.driver.current_url)

                issues = self.find_issues(soup)
                if issues:
                    with self._issues_lock:
                        self._issues.extend(issues)
                    self._logger.info(
                        f"[{threading.current_thread().name}] Found {len(issues)} issues on {self.driver.current_url}")

                if not self.load_extra_links(soup):
                    self._logger.debug(f"No more content to load on {page_url}. Moving to next URL.")
                    break
                else:
                    self._logger.info("Clicked to load more content, pausing...")
                    time.sleep(self._delay)

            self._url_queue.task_done()

    def _pdf_writer_worker(self):
        while not self._stop_event.wait(self._output_writer_delay):
            issues_to_process: List[FormattedIssue] = []
            with self._issues_lock:
                if not self._issues:
                    self._logger.info("[PDF-Writer] No new issues to process. Waiting...")
                    continue
                issues_to_process = list(self._issues)
                self._issues.clear()

            self._logger.info(f"[PDF-Writer] Processing {len(issues_to_process)} issues into a PDF.")
            self._output_handler.generate_report(issues_to_process)

    def request_url(self, url: str) -> bool:
        try:
            self.driver.get(url)
            return True
        except Exception as e:
            self._logger.error(f"[{threading.current_thread().name}] Failed to navigate to {url}: {e}")
            return False

    def extract_new_links(self, soup: BeautifulSoup, base_url: str):
        for link in soup.find_all('a', href=True):
            full_url = urljoin(base_url, link['href'])
            with self._visited_urls_lock:
                if self.is_url_in_website(full_url) and full_url not in self._visited_urls:
                    self._visited_urls.add(full_url)
                    self._url_queue.put(full_url)

    def is_url_in_website(self, url: str) -> bool:
        return url.startswith(self._website_url)

    @abstractmethod
    def load_extra_links(self, soup) -> bool:
        pass

    @property
    def issues(self) -> List[FormattedIssue]:
        with self._issues_lock:
            return list(self._issues)

    @abstractmethod
    def find_issues(self, main_content: BeautifulSoup) -> List[FormattedIssue]:
        pass

    @abstractmethod
    def is_page_fully_loaded(self, driver: WebDriver) -> bool:
        pass

    @property
    def website_url(self) -> str:
        return self._website_url

    def write_report(self, pdf, issues_to_process, timestamp, font_family):
        def clean_text(text: str) -> str:
            if text is None:
                return ""
            if font_is_unicode:
                return str(text)
            return str(text).encode('latin-1', 'replace').decode('latin-1')

        def make_breakable(text: str, max_chunk: int = 40) -> str:
            if not text:
                return text
            text = str(text)
            # Insert spaces after common URL separators
            for sep in ['/', '?', '&', '=', '-', '_', '.', '#']:
                text = text.replace(sep, sep + ' ')
            # If still too long, chunk by max_chunk
            if len(text) > max_chunk:
                parts = [text[i:i+max_chunk] for i in range(0, len(text), max_chunk)]
                return ' '.join(parts)
            return text

        # usable width in mm for text
        usable_width = lambda: pdf.w - pdf.l_margin - pdf.r_margin

        def write_wrapped(raw_text: str, line_height: float, min_font_size: int = 6, default_font_size: int = 12):
            """Write raw_text to the PDF in chunks that fit the usable width.
            Attempts font sizes from default_font_size down to min_font_size. Splits on spaces; if a word
            is wider than the width, splits the word into smaller chunks.
            """
            if raw_text is None:
                return
            text = make_breakable(str(raw_text))
            # Try descending font sizes
            for font_size in range(default_font_size, min_font_size - 1, -1):
                try:
                    pdf.set_font(font_family, size=font_size)
                except Exception:
                    try:
                        pdf.set_font(font_family, '', font_size)
                    except Exception:
                        pass
                maxw = usable_width() - 1.0
                # Fast path: whole text fits
                try:
                    if pdf.get_string_width(text) <= maxw:
                        pdf.multi_cell(maxw, line_height, text)
                        pdf.set_font(font_family, size=default_font_size)
                        return
                except Exception:
                    # if get_string_width fails, continue to per-word processing
                    pass
                # Split into words and greedily build lines
                words = text.split(' ')
                line = ''
                try:
                    for w in words:
                        w = w.strip()
                        if not w:
                            continue
                        # if single word bigger than width, split the word
                        if pdf.get_string_width(w) > maxw:
                            # flush current line
                            if line:
                                pdf.multi_cell(maxw, line_height, line)
                                line = ''
                            # split word into chunks that fit
                            chunk_size = max(1, int(len(w) * (maxw / (pdf.get_string_width(w) + 1))))
                            # fallback to fixed chunk if calculation fails
                            if chunk_size <= 0:
                                chunk_size = max(1, int(maxw // (pdf.get_string_width('W') or 1)))
                            i = 0
                            while i < len(w):
                                part = w[i:i+chunk_size]
                                # if even single char doesn't fit, break to avoid infinite loop
                                if pdf.get_string_width(part) > maxw and len(part) == 1:
                                    # cannot render single char; try smaller font
                                    raise RuntimeError('Single character wider than line at font size')
                                # expand part until it fits
                                j = len(part)
                                while j <= len(w) and pdf.get_string_width(w[i:i+j]) <= maxw:
                                    j += 1
                                j -= 1
                                if j <= 0:
                                    raise RuntimeError('Unable to chunk word to fit')
                                pdf.multi_cell(maxw, line_height, w[i:i+j])
                                i += j
                        else:
                            # word fits; check if it can be appended to current line
                            candidate = (line + ' ' + w).strip() if line else w
                            if pdf.get_string_width(candidate) <= maxw:
                                line = candidate
                            else:
                                # flush current line and start new one
                                if line:
                                    pdf.multi_cell(maxw, line_height, line)
                                line = w
                    if line:
                        pdf.multi_cell(maxw, line_height, line)
                        pdf.set_font(font_family, size=default_font_size)
                        return
                except Exception as e:
                    # try next smaller font size
                    continue
        # If we exhausted font sizes, write a truncated placeholder
        try:
            pdf.set_font(font_family, size=min_font_size)
            pdf.multi_cell(usable_width(), line_height, '[content truncated]')
        except Exception:
            # as last resort, skip writing
            self._logger.error('Unable to write text to PDF (final fallback).')

        pdf.add_page()
        pdf.set_font(font_family, size=12)

        # --- Document Header ---
        pdf.set_font(font_family, 'B', 16)
        try:
            pdf.cell(usable_width(), 10, f"Issue Report - {timestamp}", align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        except Exception:
            # fallback to center with full width
            pdf.cell(0, 10, f"Issue Report - {timestamp}", align='C')
        pdf.ln(10)

        for issue in issues_to_process:
            # --- Issue Title ---
            pdf.set_font(font_family, 'B', 14)
            write_wrapped(clean_text(issue.title), line_height=8, default_font_size=14)

            # --- Metadata ---
            pdf.set_font(font_family, '', 10)
            write_wrapped(make_breakable(clean_text(f"URL: {issue.url}")), line_height=5)
            write_wrapped(make_breakable(clean_text(f"Date: {issue.date}")), line_height=5)
            write_wrapped(make_breakable(f"Type: {getattr(issue.type, 'name', str(issue.type))}"), line_height=5)
            pdf.ln(5)

            # --- Question ---
            pdf.set_font(font_family, 'B', 12)
            write_wrapped('Question:', line_height=8, default_font_size=12)
            pdf.set_font(font_family, '', 11)
            write_wrapped(make_breakable(clean_text(issue.question)), line_height=6, default_font_size=11)
            pdf.ln(5)

            # --- Answer ---
            pdf.set_font(font_family, 'B', 12)
            write_wrapped('Answer:', line_height=8, default_font_size=12)
            pdf.set_font(font_family, '', 11)
            write_wrapped(make_breakable(clean_text(issue.answer)), line_height=6, default_font_size=11)

            # --- Separator ---
            pdf.ln(10)
            x = pdf.l_margin
            y = pdf.get_y()
            line_width = usable_width()
            pdf.line(x, y, x + line_width, y)
            pdf.ln(10)
