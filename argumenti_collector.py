"""
Collector for argumenti.ru
"""
import datetime
import re
from typing import List, Optional

from bs4 import BeautifulSoup

from base_collector import BaseCollector


class ArgumentiCollector(BaseCollector):
    """Collector for argumenti.ru"""
    def __init__(self):
        super().__init__("argumenti.ru")
        self.base_url = "https://argumenti.ru"
        self.start_page = 116

    def get_search_url(self, page: int) -> str:
        """
        Generates the URL for the page with all the news
        """
        if page == 1:
            return f"{self.base_url}/news/"
        else:
            return f"{self.base_url}/news/{page}/"

    def extract_article_urls_from_search(self, soup: BeautifulSoup) -> List[str]:
        """
        Extracts the URL of articles from the news list page
        """
        urls = []

        articles = soup.find_all('article', class_='col')

        for article in articles:
            link_tag = article.find('h3', class_='col_header-small')
            if link_tag:
                link = link_tag.find('a', href=True)
                if link:
                    href = link.get('href', '')

                    if href.startswith('http'):
                        full_url = href
                    elif href.startswith('/'):
                        full_url = f"{self.base_url}{href}"
                    else:
                        full_url = f"{self.base_url}/{href}"

                    if full_url not in urls:
                        urls.append(full_url)

        if not urls:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')

                if re.search(r'/\d{4}/\d{2}/\d{2}/', href):
                    if href.startswith('http'):
                        full_url = href
                    elif href.startswith('/'):
                        full_url = f"{self.base_url}{href}"
                    else:
                        full_url = f"{self.base_url}/{href}"

                    if full_url not in urls:
                        urls.append(full_url)

        return urls

    def extract_article_date_from_article(self, soup: BeautifulSoup, url: str) -> Optional[datetime.datetime]:
        """
        Extracts the date of the article from the article page.
        """
        meta_date = soup.find('meta', {'property': 'article:published_time'})
        if meta_date and meta_date.get('content'):
            try:
                date_str = meta_date.get('content')
                if 'T' in date_str:
                    date_part = date_str.split('T')[0]
                    return datetime.datetime.strptime(date_part, "%Y-%m-%d")
            except (ValueError, AttributeError):
                pass

        date_elem = soup.find('span', id='date_insert')
        if date_elem:
            date_text = date_elem.get_text(strip=True)
            match = re.search(r'(\d{1,2})\s+([а-я]+)\s+(\d{4})', date_text.lower())
            if match:
                try:
                    day = int(match.group(1))
                    month_str = match.group(2)
                    year = int(match.group(3))

                    months = {
                        'января': 1, 'февраля': 2, 'марта': 3, 'апреля': 4,
                        'мая': 5, 'июня': 6, 'июля': 7, 'августа': 8,
                        'сентября': 9, 'октября': 10, 'ноября': 11, 'декабря': 12
                    }
                    month = months.get(month_str)
                    if month:
                        return datetime.datetime(year, month, day)
                except (ValueError, KeyError):
                    pass

        url_match = re.search(r'/(\d{4})/(\d{2})/(\d{2})/', url)
        if url_match:
            year = int(url_match.group(1))
            month = int(url_match.group(2))
            day = int(url_match.group(3))
            return datetime.datetime(year, month, day)

        return None

    def extract_article_text(self, soup: BeautifulSoup, url: str) -> str:
        """
        Extracts the full text of the article
        """
        article_body = soup.find('div', class_='publtxt')
        if not article_body:
            article_body = soup.find('div', itemprop='articleBody')

        if not article_body:
            article_body = soup.find('main', id='main_news')
        if not article_body:
            article_body = soup.find('article')

        if not article_body:
            return "NOT FOUND"

        paragraphs = []

        for p in article_body.find_all('p'):
            if p.find_parent('blockquote'):
                continue

            text_parts = []

            for element in p.children:
                if element.name == 'a':
                    link_text = element.get_text(strip=True)
                    if link_text:
                        if text_parts and not text_parts[-1].endswith(' '):
                            text_parts.append(' ')
                        text_parts.append(link_text)
                        text_parts.append(' ')
                else:
                    if isinstance(element, str):
                        text = element
                    else:
                        text = element.get_text()

                    if text:
                        text_parts.append(text)

            full_text = ''.join(text_parts)
            full_text = re.sub(r'\s+', ' ', full_text).strip()

            if full_text:
                paragraphs.append(full_text)

        if not paragraphs:
            text = article_body.get_text(strip=True)
            if text:
                return text
            return "NOT FOUND"

        return '\n\n'.join(paragraphs)
