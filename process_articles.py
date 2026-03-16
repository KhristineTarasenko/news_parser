"""
Text processing script for collected articles.
"""
import re
import pathlib
import string
import glob
from typing import List, Tuple
import pymorphy3
import nltk
from nltk.corpus import stopwords as nltk_stopwords

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

INPUT_DIR = pathlib.Path(".")
OUTPUT_DIR = pathlib.Path("processed_articles")


class TextProcessor:
    """Class for processing text files"""

    def __init__(self):
        self.morph = pymorphy3.MorphAnalyzer()

        self.stopwords = set(nltk_stopwords.words('russian'))
        russian_punct = '—–«»…“”'
        all_punct = string.punctuation + russian_punct
        self.punctuation_table = str.maketrans(
            all_punct,
            ' ' * len(all_punct)
        )

        self.url_pattern = re.compile(
            r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
            r'|www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?'
            r'|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?'
        )

    def remove_urls(self, text: str) -> str:
        """
        Remove URLs from text
        """
        text = self.url_pattern.sub('', text)

        text = re.sub(r'\s+', ' ', text).strip()

        return text

    def fully_process_text(self, text: str) -> str:
        """
        Full processing: lowercase, punctuation removal, stopwords removal, lemmatization
        """
        if not text:
            return ""

        text = self.remove_urls(text)

        text = text.lower()

        text = text.translate(self.punctuation_table)

        text = re.sub(r'\s+', ' ', text).strip()

        if not text:
            return ""

        words = text.split()

        processed_words = []

        for word in words:
            if word in self.stopwords:
                continue

            try:
                parsed = self.morph.parse(word)[0]
                word = parsed.normal_form
            except Exception:
                pass

            if word:
                processed_words.append(word)

        return ' '.join(processed_words)

    def read_articles(self, input_file: pathlib.Path) -> List[str]:
        """
        Read articles from file
        """
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                content = f.read()

            articles = content.split('\n\n')

            cleaned_articles = []
            for article in articles:
                article = article.strip()
                if not article:
                    continue

                lines = article.split('\n')
                if len(lines) >= 2:
                    text = ' '.join(lines[1:]).strip()
                    if text:
                        cleaned_articles.append(text)
                else:
                    cleaned_articles.append(article)

            return cleaned_articles

        except Exception as e:
            return []

    def process_file(self, input_file: pathlib.Path) -> Tuple[List[str], List[str]]:
        """
        Process a single file

        """
        articles = self.read_articles(input_file)

        if not articles:
            return [], []

        fully_processed = []
        only_links_removed = []

        for article in articles:
            full_processed = self.fully_process_text(article)
            if full_processed:
                fully_processed.append(full_processed)

            links_removed = self.remove_urls(article)
            if links_removed:
                only_links_removed.append(links_removed)

        return fully_processed, only_links_removed


def setup_directories():
    """Create output directory if it doesn't exist"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def find_input_files():
    """Find the specific temp files"""
    target_files = [
        "temp_argumenti.ru_page_840.txt",
        "temp_360.ru_page_3941.txt"
    ]

    found_files = []
    for file_pattern in target_files:
        matches = glob.glob(file_pattern)
        if matches:
            found_files.extend(matches)

    return [pathlib.Path(f) for f in found_files]


def process_all_files():
    """Process the specific temp files"""

    input_files = find_input_files()

    if not input_files:
        return

    processor = TextProcessor()

    results = {}

    for input_file in input_files:
        fully_processed, only_links_removed = processor.process_file(input_file)

        if fully_processed:
            base_name = input_file.name.replace('temp_', '')
            fully_output = OUTPUT_DIR / f"fully_processed_{base_name}"
            with open(fully_output, 'w', encoding='utf-8') as f:
                for article in fully_processed:
                    f.write(article + '\n\n')

        if only_links_removed:
            base_name = input_file.name.replace('temp_', '')
            links_output = OUTPUT_DIR / f"no_links_{base_name}"
            with open(links_output, 'w', encoding='utf-8') as f:
                for article in only_links_removed:
                    f.write(article + '\n\n')

        original_count = len(processor.read_articles(input_file))
        results[input_file.name] = {
            'original': original_count,
            'fully_processed': len(fully_processed),
            'links_removed': len(only_links_removed)
        }

    return results


def main():
    setup_directories()
    process_all_files()


if __name__ == "__main__":
    main()