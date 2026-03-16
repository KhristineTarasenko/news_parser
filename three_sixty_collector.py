"""
Collector for 360.ru
"""
import datetime
import re
from typing import List, Optional

from bs4 import BeautifulSoup

from base_collector import BaseCollector


class ThreeSixtyCollector(BaseCollector):

    def __init__(self):
        super().__init__("360.ru")
        self.base_url = "https://360.ru"
        self.start_page = 547

    def get_search_url(self, page: int) -> str:
        return f"{self.base_url}/news/?page={page}"

    def extract_article_urls_from_search(self, soup: BeautifulSoup) -> List[str]:
        """Extract article URLs from the page"""
        urls = []

        for link in soup.find_all('a', href=True):
            href = link.get('href', '')

            if '/news/' in href and '?page=' not in href and len(href) > 10:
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
        """Extract date from article page"""
        meta_date = soup.find('meta', {'property': 'article:published_time'})
        if meta_date and meta_date.get('content'):
            try:
                date_str = meta_date.get('content')
                if 'T' in date_str:
                    date_part = date_str.split('T')[0]
                    return datetime.datetime.strptime(date_part, "%Y-%m-%d")
            except (ValueError, AttributeError):
                pass

        url_match = re.search(r'/(\d{4})/(\d{2})/(\d{2})/', url)
        if url_match:
            year = int(url_match.group(1))
            month = int(url_match.group(2))
            day = int(url_match.group(3))
            return datetime.datetime(year, month, day)

        return None

    def extract_article_text(self, soup: BeautifulSoup, url: str) -> str:
        """Extract FULL article text from all paragraphs with proper spacing"""
        all_text = []

        content_blocks = soup.find_all('div', class_='_1redq710')
        if not content_blocks:
            content_blocks = soup.find_all('div', class_='dcuz920')

        for block in content_blocks:
            paragraphs = block.find_all('p', class_='dcuz920')
            if paragraphs:
                for p in paragraphs:
                    text = ''
                    for element in p.children:
                        if element.name == 'a':
                            link_text = element.get_text(strip=True)
                            if link_text:
                                text += ' ' + link_text + ' '
                        else:
                            if isinstance(element, str):
                                text += element
                            else:
                                text += element.get_text()

                    text = re.sub(r'\s+', ' ', text).strip()
                    if text and len(text) > 20:
                        all_text.append(text)
            else:
                text = block.get_text(separator=' ', strip=True)
                if text and len(text) > 20:
                    all_text.append(text)

        if not all_text:
            article_tag = soup.find('article')
            if article_tag:
                for p in article_tag.find_all('p'):
                    text = ''
                    for element in p.children:
                        if element.name == 'a':
                            link_text = element.get_text(strip=True)
                            if link_text:
                                text += ' ' + link_text + ' '
                        else:
                            if isinstance(element, str):
                                text += element
                            else:
                                text += element.get_text()
                    text = re.sub(r'\s+', ' ', text).strip()
                    if text and len(text) > 20:
                        all_text.append(text)

        return '\n\n'.join(all_text) if all_text else "NOT FOUND"