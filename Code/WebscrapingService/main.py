import logging
import os

import dotenv
from src import WebscrapingRunner

# init .env


if __name__ == '__main__':
    dotenv.load_dotenv()
    pdf_path_dir = os.getenv("WEBSCRAPPER_PDF_FOLDER")
    
    runner = WebscrapingRunner(lvl=logging.DEBUG, pdf_path_dir=pdf_path_dir)
    runner.run()