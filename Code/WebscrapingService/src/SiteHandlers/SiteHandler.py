from urllib.parse import urljoin
import time
import threading
import queue
from datetime import datetime

import html2text
from logging import Logger
from typing import List, Optional
from abc import ABC, abstractmethod

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.common.exceptions import TimeoutException

from ..Types.FormatedIssue import FormattedIssue


class SiteHandler(ABC):

    def __init__(self, website_url: str, logger: Logger, tmp_dir: str = "/tmp", delay: float = 10.0,
                 num_scraper_threads: int = 1):
        self._logger = logger
        self._website_url = website_url
        self._tmp_dir = tmp_dir
        self._delay = delay
        self._num_scraper_threads = num_scraper_threads
        self._issues: List[FormattedIssue] = []

        self._url_queue = queue.Queue()
        self._found_issues: List[FormattedIssue] = []
        self._issues_lock = threading.Lock()
        self._visited_urls: set[str] = set()
        self._visited_urls_lock = threading.Lock()

        self._stop_event = threading.Event()
        self._threads: List[threading.Thread] = []

        options = webdriver.ChromeOptions()
        # options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        self.driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()),
            options=options
        )
        self.html2text = html2text.HTML2Text()
        self._logger.info("Selenium WebDriver initialized.")

    def start(self):
        self._logger.info(f"Starting scrape of {self._website_url} with {self._num_scraper_threads} scraper threads.")
        self._stop_event.clear()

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
                    WebDriverWait(self.driver, 10).until(self.is_page_fully_loaded)
                except TimeoutException:
                    self._logger.warning(f"Timed out waiting for content on {self.driver.current_url}")
                    break  # Exit inner loop for this page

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
        while not self._stop_event.wait(60):
            issues_to_process: List[FormattedIssue] = []
            with self._issues_lock:
                if not self._issues:
                    self._logger.info("[PDF-Writer] No new issues to process. Waiting...")
                    continue
                issues_to_process = list(self._issues)
                self._issues.clear()
            self._logger.info(f"[PDF-Writer] Processing {len(issues_to_process)} issues into a PDF.")
            self.to_pdf(issues_to_process)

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

    def to_pdf(self, issues_to_process: List[FormattedIssue]):
        if not issues_to_process:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self._tmp_dir}/issues_report_{timestamp}.pdf"

        self._logger.info(f"Generating PDF: {filename}")

        with open(filename.replace(".pdf", ".txt"), "w") as f:
            f.write(f"Issue Report - {timestamp}\n")
            f.write("=" * 30 + "\n\n")
            for issue in issues_to_process:
                f.write(f"Title: {issue.title}\n")
                f.write(f"URL: {issue.url}\n\n")

        self._logger.info(f"Successfully generated report for {len(issues_to_process)} issues.")

    @property
    def website_url(self) -> str:
        return self._website_url