"""
Base classes for collecting articles into single files.
"""
import datetime
import pathlib
import re
import time
import threading
import pickle
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

user_agents = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


class BaseCollector(ABC):
    """
    Base class for collecting articles from a single site into one file.
    """

    def __init__(self, site_name: str, headers: dict = None):
        self.site_name = site_name
        self.start_date = datetime.datetime(2025, 1, 1)
        self.end_date = datetime.datetime(2025, 12, 31, 23, 59, 59)

        self.keywords = [
            'китай', 'китая', 'китаю', 'китаем', 'китае',

            'китайский', 'китайского', 'китайскому', 'китайским', 'китайском',

            'китайская', 'китайской', 'китайскую',

            'китайское',

            'китайские', 'китайских', 'китайскими',

            'китаец', 'китайца', 'китайцу', 'китайцем', 'китайце',

            'китайцы', 'китайцев', 'китайцам', 'китайцами', 'китайцах',

            'китаянка', 'китаянки', 'китаянке', 'китаянку', 'китаянкой', 'китаянке',
            'китайки', 'китайка', 'китаянок', 'китаянкам', 'китаянками', 'китаянках',

            'поднебесная',
            'кнр',
        ]

        self.headers = headers or {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            "User-Agent": random.choice(user_agents),
        }

        self.timeout = 15
        self.delay_between_requests = 0.2
        self.delay_between_pages = 1
        self.start_page = 1
        self.max_workers = 10

        self.articles = []
        self.articles_with_dates = []
        self.articles_lock = threading.Lock()

        self.processed_urls = set()
        self.processed_lock = threading.Lock()
        self.failed_urls = []
        self.failed_lock = threading.Lock()

        self.session = requests.Session()
        self.session.headers.update(self.headers)

        adapter = requests.adapters.HTTPAdapter(
            pool_connections=50,
            pool_maxsize=50,
            max_retries=2,
            pool_block=False
        )
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)

        self._keyword_regex = None

        self.cache_dir = pathlib.Path("cache")
        self.cache_dir.mkdir(exist_ok=True)

        self.last_temp_file = None

        self.forbidden_count = 0
        self.last_ua_rotation = time.time()

    @abstractmethod
    def get_search_url(self, page: int) -> str:
        """Get search URL for next page"""
        pass

    @abstractmethod
    def extract_article_urls_from_search(self, soup: BeautifulSoup) -> List[str]:
        """Extract article URLs from search page"""
        pass

    @abstractmethod
    def extract_article_date_from_article(self, soup: BeautifulSoup, url: str) -> Optional[datetime.datetime]:
        """Extract article date from article page"""
        pass

    @abstractmethod
    def extract_article_text(self, soup: BeautifulSoup, url: str) -> str:
        """Extract article text from article page"""
        pass

    def get_cache_key(self, url: str) -> str:
        """Creates a key for the URL"""
        return hashlib.md5(url.encode()).hexdigest()

    def save_to_cache(self, url: str, data: dict) -> None:
        """Saves data to the cache"""
        cache_file = self.cache_dir / f"{self.get_cache_key(url)}.pkl"
        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(data, f)
        except Exception:
            pass

    def load_from_cache(self, url: str) -> Optional[dict]:
        """Loads data from the cache"""
        cache_file = self.cache_dir / f"{self.get_cache_key(url)}.pkl"
        if cache_file.exists():
            try:
                with open(cache_file, 'rb') as f:
                    return pickle.load(f)
            except Exception:
                return None
        return None

    def rotate_user_agent(self):
        """Changing the User Agent in case of problems"""
        new_ua = random.choice(user_agents)
        self.session.headers.update({"User-Agent": new_ua})
        self.forbidden_count = 0
        self.last_ua_rotation = time.time()

    def make_request(self, url: str, max_retries: int = 15) -> Optional[requests.Response]:
        """Make HTTP request with 15 retries"""
        for attempt in range(max_retries):
            try:
                time.sleep(self.delay_between_requests)

                response = self.session.get(
                    url=url,
                    timeout=self.timeout
                )

                if response.status_code == 200:
                    return response

                elif response.status_code == 503:
                    wait_time = min(1 * (attempt + 1), 10)
                    time.sleep(wait_time)

                elif response.status_code == 429:
                    wait_time = 5
                    time.sleep(wait_time)

                elif response.status_code == 403:
                    self.forbidden_count += 1
                    if self.forbidden_count >= 3 or time.time() - self.last_ua_rotation > 300:
                        self.rotate_user_agent()
                    time.sleep(3)

                else:
                    if attempt < max_retries - 1:
                        time.sleep(1)
                    else:
                        return None

            except requests.exceptions.ConnectionError:
                time.sleep(2)

            except requests.exceptions.Timeout:
                time.sleep(2)

            except requests.exceptions.RequestException as e:
                if attempt < max_retries - 1:
                    time.sleep(1)
                else:
                    return None

        return None

    def make_request_fast(self, url: str, max_retries: int = 15) -> Optional[requests.Response]:
        """Fast request with 15 retries and debug output"""
        for attempt in range(max_retries):
            try:
                time.sleep(0.1)

                response = self.session.get(
                    url=url,
                    timeout=self.timeout
                )

                if response.status_code == 200:
                    return response

                elif response.status_code == 503:
                    wait_time = min(1 * (attempt + 1), 10)
                    if attempt < max_retries - 1:
                        time.sleep(wait_time)
                    else:
                        return None

                elif response.status_code == 403:
                    if attempt == max_retries - 1:
                        self.rotate_user_agent()
                    time.sleep(2)

                else:
                    if attempt < max_retries - 1:
                        time.sleep(1)
                    else:
                        return None

            except requests.exceptions.ConnectionError:
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    return None

            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    return None

            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(1)
                else:
                    return None

        return None

    def is_date_in_range(self, date: Optional[datetime.datetime]) -> bool:
        """Check if date is within target range"""
        if not date:
            return False
        return self.start_date <= date <= self.end_date

    def contains_keyword(self, text: str) -> bool:
        """
        Checks  the presence of the word "китай" and its derivatives in the text.
        """
        if not text:
            return False

        if self._keyword_regex is None:
            escaped = [re.escape(k) for k in self.keywords]
            self._keyword_regex = re.compile('|'.join(escaped), re.IGNORECASE)

        return bool(self._keyword_regex.search(text))

    def process_single_article(self, url: str) -> Optional[Tuple[datetime.datetime, str, str]]:
        """
        Process single article
        """
        with self.processed_lock:
            if url in self.processed_urls:
                return None
            self.processed_urls.add(url)

        cached_data = self.load_from_cache(url)
        if cached_data:
            date = cached_data.get('date')
            text = cached_data.get('text')
            if date and text:
                if self.is_date_in_range(date) and self.contains_keyword(text):
                    return date, url, text
                else:
                    return None

        response = self.make_request_fast(url)
        if not response:
            with self.failed_lock:
                self.failed_urls.append(url)
            return None

        soup = BeautifulSoup(response.text, 'lxml')

        date = self.extract_article_date_from_article(soup, url)
        if not date:
            return None

        if not self.is_date_in_range(date):
            return None

        text = self.extract_article_text(soup, url)
        if not text or text == "NOT FOUND":
            return None

        if not self.contains_keyword(text):
            return None

        self.save_to_cache(url, {'date': date, 'text': text})

        return date, url, text

    def collect_articles(self, max_pages: int = 30000) -> None:
        """
        Main method to collect articles
        """
        page = self.start_page
        found_before_2025 = False

        while page <= max_pages and not found_before_2025:
            search_url = self.get_search_url(page)

            response = self.make_request(search_url)

            if not response:
                page += 1
                time.sleep(self.delay_between_pages)
                continue

            soup = BeautifulSoup(response.text, 'lxml')

            urls = self.extract_article_urls_from_search(soup)

            if not urls:
                page += 1
                time.sleep(self.delay_between_pages)
                continue

            new_urls = []
            with self.processed_lock:
                for url in urls:
                    if url not in self.processed_urls:
                        new_urls.append(url)

            if not new_urls:
                page += 1
                time.sleep(self.delay_between_pages)
                continue

            articles_found = []

            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_url = {
                    executor.submit(self.process_single_article, url): url
                    for url in new_urls
                }

                for i, future in enumerate(as_completed(future_to_url), 1):
                    url = future_to_url[future]
                    try:
                        result = future.result()
                        if result:
                            date, article_url, text = result
                            articles_found.append((article_url, text))

                            if date and date.year < 2025:
                                found_before_2025 = True
                                executor.shutdown(wait=False, cancel_futures=True)
                                break
                    except Exception as e:
                        with self.failed_lock:
                            self.failed_urls.append(url)

            with self.articles_lock:
                for url, text in articles_found:
                    self.articles.append(text)
                    self.articles_with_dates.append((url, text))

            if len(articles_found) > 0:
                temp_file = pathlib.Path(f"temp_{self.site_name}_page_{page}.txt")
                self._save_temp_results(temp_file)

            if found_before_2025:
                break

            page += 1
            time.sleep(self.delay_between_pages)

    def _save_temp_results(self, temp_file: pathlib.Path) -> None:
        """
        Saves temporary results
        """
        if not self.articles_with_dates:
            return

        try:
            if self.last_temp_file and self.last_temp_file.exists():
                if self.site_name in str(self.last_temp_file):
                    self.last_temp_file.unlink()

            with self.articles_lock:
                with open(temp_file, 'w', encoding='utf-8') as f:
                    for url, text in self.articles_with_dates:
                        f.write(f"{url}\n")
                        f.write(f"{text}\n\n")

            self.last_temp_file = temp_file

        except PermissionError:
            pass

        except Exception:
            pass
