"""
Main script to collect articles from 360.ru and argumenti.ru.
"""
import pathlib
import shutil
import os
import glob


def cleanup_old_files():
    """Deletes all old temporary files before launching"""

    temp_files = glob.glob("temp_*.txt")
    for file in temp_files:
        try:
            os.remove(file)

        except Exception as e:
            pass


def collect_from_360():
    """Collect articles from 360.ru"""
    from three_sixty_collector import ThreeSixtyCollector

    collector = ThreeSixtyCollector()
    collector.collect_articles(max_pages=30000)

    count = len(collector.articles)
    print(f"360.ru: найдено {count} статей")

    return count


def collect_from_argumenti():
    """Collect articles from argumenti.ru"""
    from argumenti_collector import ArgumentiCollector

    collector = ArgumentiCollector()
    collector.collect_articles(max_pages=30000)

    count = len(collector.articles)
    print(f"argumenti.ru: найдено {count} статей")

    return count


def main():
    cleanup_old_files()

    count_360 = collect_from_360()
    count_argumenti = collect_from_argumenti()

    print(f"360.ru: {count_360}")
    print(f"argumenti.ru: {count_argumenti}")


if __name__ == "__main__":
    main()