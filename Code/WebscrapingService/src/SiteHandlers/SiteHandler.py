from urllib.parse import urljoin
import logging
import time
import threading
import queue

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

from ..OutputHandlers import OutputHandler
from ..Types.FormatedIssue import FormattedIssue
from ..Cache.Cache import Cache


class SiteHandler(ABC):

    def __init__(
            self,
            website_url: str,
            logger: Logger,
            output_handler: OutputHandler,
            delay: float = 10.0,
            num_scraper_threads: int = 1,
            output_writer_delay: float = 20.0,
            headless: bool = True,
            output_prefix: str = "issue_",
            cache: Cache = Cache(),
            delay_between_requests: float = 1.0
    ):
        self._logger = logger
        self._website_url = website_url
        self._delay = delay
        self._num_scraper_threads = num_scraper_threads
        self._issues: List[FormattedIssue] = []
        self._output_handler = output_handler
        self._output_writer_delay = output_writer_delay
        self._output_prefix = output_prefix
        self._delay_between_requests = delay_between_requests

        self._cache = cache
        self._key_visited_urls = f"visited_urls"
        self._key_unvisited_urls = f"unvisited_urls"

        self._url_queue = queue.Queue()
        self._found_issues: List[FormattedIssue] = []
        self._issues_lock = threading.Lock()
        self._visited_urls: set[str] = set()
        self._visited_urls_lock = threading.Lock()

        self._stop_event = threading.Event()
        self._threads: List[threading.Thread] = []

        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--output=/dev/null")
        options.add_experimental_option('excludeSwitches', ['enable-logging'])

        logging.getLogger("requests").setLevel(logging.CRITICAL)
        logging.getLogger("urllib3").setLevel(logging.CRITICAL)
        logging.getLogger('selenium').setLevel(logging.CRITICAL)
        logging.getLogger('webdriver_manager').setLevel(logging.CRITICAL)

        self.driver = webdriver.Chrome(
            service=ChromeService(ChromeDriverManager().install()),
            options=options
        )
        self._logger.info("Selenium WebDriver initialized.")

        self.load_from_cache()

    def set_first_page(self, new_url: str):
        self._url_queue.put(new_url)
        self._visited_urls.add(new_url)

    def start(self):
        self._logger.info(f"Starting scrape of {self._website_url} with {self._num_scraper_threads} scraper threads.")
        self._stop_event.clear()

        if len(self._url_queue.queue) == 0:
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
        self._url_queue.empty()

    def _scraper_worker(self):
        while not self._stop_event.is_set():
            try:

                page_url = self._url_queue.get(timeout=1)
            except queue.Empty:
                continue

            self._logger.critical(f"Scraping {page_url}...")
            if not self.request_url(page_url):
                # self._url_queue.task_done()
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

            self.load_to_cache(self._visited_urls, self._url_queue)

            issues_to_process: List[FormattedIssue] = []
            with self._issues_lock:
                if not self._issues:
                    self._logger.info("[PDF-Writer] No new issues to process. Waiting...")
                    continue
                issues_to_process = list(self._issues)
                self._issues.clear()

            self._logger.info(f"[PDF-Writer] Processing {len(issues_to_process)} issues into a PDFs.")
            for issue in issues_to_process:
                self._output_handler.generate_report([issue], self._output_prefix)

    def request_url(self, url: str) -> bool:
        try:
            time.sleep(self._delay_between_requests)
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
                    full_url = full_url.split('#')[0] # pode ter um bug, mas depois descobre-se
                    self._visited_urls.add(full_url)
                    self._url_queue.put(full_url)

    def is_url_in_website(self, url: str) -> bool:
        return url.startswith(self._website_url)

    def load_from_cache(self) -> None:
        try:
            visited = self._cache.get(self.website_url, self._key_visited_urls) or ""
            unvisited = self._cache.get(self.website_url, self._key_unvisited_urls) or ""
        except Exception as e:
            self._logger.debug(f"Failed to load cache for {self.website_url}: {e}")
            return
        try:
            visited_set = {u.strip() for u in visited.split(',') if u.strip()}
            unvisited_list = [u.strip() for u in unvisited.split(',') if u.strip()]
            self._logger.debug(f"Loaded {len(visited_set)} visited URLs and {len(unvisited_list)} unvisited URLs from cache.")
        except Exception:
            visited_set = set()
            unvisited_list = []

        with self._visited_urls_lock:
            # preserve any existing visited URLs
            self._visited_urls.update(visited_set)
            for url in unvisited_list:
                self._url_queue.put(url)

    def load_to_cache(self, visited: set, unvisited: queue.Queue) -> None:
        visited_set = set(visited) if visited else set()
        unvisited_list = list(unvisited.queue) if unvisited else []

        visited_str = ','.join(sorted(visited_set)) if visited_set else ''
        unvisited_str = ','.join(unvisited_list) if unvisited_list else ''

        if visited_str:
            self._cache.set(self.website_url, self._key_visited_urls, visited_str)
        if unvisited_str:
            self._cache.set(self.website_url, self._key_unvisited_urls, unvisited_str)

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

