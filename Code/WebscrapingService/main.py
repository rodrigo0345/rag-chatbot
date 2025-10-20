import logging
import os
import sys

import dotenv
import argparse

from selenium.webdriver.common.bidi.log import LogLevel

# Make the workspace root (the directory that contains the top-level `Code` folder)
# available on sys.path so imports like `import Code.WebscrapingService...` work
# even when running this file from inside `Code/WebscrapingService`.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src import WebscrapingRunner

# init .env


if __name__ == '__main__':
    dotenv.load_dotenv()
    pdf_path_dir = os.getenv("WEBSCRAPPER_PDF_FOLDER")

    parser = argparse.ArgumentParser()
    parser.add_argument('-d', '--output-dir', help='Folder to save the output PDF files', default=pdf_path_dir,
                        type=str)
    parser.add_argument('-l', '--log-level', help='debug|info|warning|error', default='info', type=str)
    parser.add_argument('-w', '--website', help='koha_docs|koha_github_issues|marc_docs|redmine_issues', type=str, required=True)
    parser.add_argument('--headless', help='Hide chrome webscrapper GUI', action='store_true')

    args = parser.parse_args()
    runner = WebscrapingRunner(args)
    runner.run()