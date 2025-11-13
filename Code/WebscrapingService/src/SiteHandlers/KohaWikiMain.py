import os
import re
import logging
import io
from datetime import datetime
from dataclasses import dataclass
from typing import List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag
from PIL import Image
from fpdf import FPDF
from dotenv import load_dotenv

import google.generativeai as genai
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException




logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("KohaWikiScraper")

@dataclass
class WikiSection:
    title: str
    content: str
    url: str
    date: str

class PdfGenerator:
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logger.info(f"Diretório de saída '{self.output_dir}' criado.")

    def _sanitize_filename(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r'[àáâãäå]', 'a', text)
        text = re.sub(r'[èéêë]', 'e', text)
        text = re.sub(r'[ìíîï]', 'i', text)
        text = re.sub(r'[òóôõö]', 'o', text)
        text = re.sub(r'[ùúûü]', 'u', text)
        text = re.sub(r'[ç]', 'c', text)
        text = re.sub(r'[\s/\\-]+', '_', text)
        text = re.sub(r'[^\w_.-]', '', text)
        return text[:100]

    class PdfGenerator:
        def __init__(self, output_dir: str):
            self.output_dir = output_dir
            if not os.path.exists(self.output_dir):
                os.makedirs(self.output_dir)
                logger.info(f"Diretório de saída '{self.output_dir}' criado.")

    def _sanitize_filename(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r'[àáâãäå]', 'a', text)
        text = re.sub(r'[èéêë]', 'e', text)
        text = re.sub(r'[ìíîï]', 'i', text)
        text = re.sub(r'[òóôõö]', 'o', text)
        text = re.sub(r'[ùúûü]', 'u', text)
        text = re.sub(r'[ç]', 'c', text)
        text = re.sub(r'[\s/\\-]+', '_', text)
        text = re.sub(r'[^\w_.-]', '', text)
        return text[:100]

    def generate_pdf(self, section: WikiSection):

        font_path = 'DejaVuSans.ttf'
        if not os.path.exists(font_path):
            logger.error(f"ERRO: Ficheiro da fonte '{font_path}' não encontrado. Por favor, descarregue-o e coloque-o na mesma pasta que o script.")
            return

        pdf = FPDF()
        pdf.add_page()
        pdf.add_font('DejaVu', '', font_path, uni=True)

        # Título
        pdf.set_font("DejaVu", size=18)
        pdf.cell(0, 10, section.title, 0, 1, 'C')
        pdf.ln(10)

        # Conteúdo
        pdf.set_font("DejaVu", size=12)
        pdf.multi_cell(0, 10, section.content)
        pdf.ln(5)

        # Metadados
        pdf.set_font("DejaVu", size=8)
        pdf.set_text_color(128) # Cor cinza para metadados

        # 1. Linha da Data
        pdf.cell(0, 5, f"Data de extração: {section.date}", 0, 1)

        # 2. Linha da Fonte (com link clicável)
        pdf.cell(20, 5, "Fonte: ", 0, 0) # Rótulo "Fonte: "

        # Salva a posição X e Y atuais para definir a área do link
        x_start = pdf.get_x()
        y_start = pdf.get_y()

        # Define o link com a URL
        link_id = pdf.set_link(section.url)

        # Define a cor do link (azul) e sublinha
        pdf.set_text_color(0, 0, 255) # Azul
        pdf.set_font("", style="U") # Sublinhado

        # Escreve a URL
        pdf.cell(0, 5, section.url, 0, 1, link=link_id) # O link preenche o resto da largura da célula

        # Volta à cor e estilo originais
        pdf.set_text_color(128)
        pdf.set_font("", style="")

        filename = self._sanitize_filename(section.title) + ".pdf"
        filepath = os.path.join(self.output_dir, filename)

        try:
            pdf.output(filepath)
            logger.info(f"SUCESSO: PDF gerado com sucesso em '{filepath}'")
        except Exception as e:
            logger.error(f"FALHA: Não foi possível gerar o PDF '{filepath}': {e}")



class KohaWikiScraper:

    WIKI_URL = "https://wiki.ibict.br/index.php/Usuários_do_Koha"

    def __init__(self, output_dir: str):
        self.pdf_generator = PdfGenerator(output_dir)
        self.llm_model = self._setup_llm()
        self.driver = self._setup_driver()

    def _setup_llm(self):
        try:
            load_dotenv()
            api_key = os.getenv("GOOGLE_API_KEY")

            if not api_key:
                raise ValueError("GOOGLE_API_KEY não encontrada no ficheiro .env")
            genai.configure(api_key=api_key)

            logger.info("Modelo Gemini (gemini-pro-vision) configurado com sucesso.")
            return genai.GenerativeModel('gemini-2.5-flash')
        except Exception as e:
            logger.error(f"Falha ao configurar o modelo Gemini: {e}")
            return None

    def _setup_driver(self):

        logger.info("A inicializar o driver do Selenium...")
        options = webdriver.ChromeOptions()
        options.add_argument("--start-maximized")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--log-level=3")
        try:
            service = ChromeService(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            driver.set_page_load_timeout(45)
            logger.info("Driver do Selenium inicializado com sucesso.")
            return driver
        except Exception as e:
            logger.error(f"Não foi possível inicializar o Selenium: {e}")
            raise

    def get_image_description(self, image_url: str) -> str:
        if not self.llm_model:
            return "[Descrição não disponível: LLM não configurada]"
        try:
            logger.info(f"A obter descrição da imagem: {image_url.split('/')[-1]}")
            response = requests.get(image_url, stream=True, timeout=15)
            response.raise_for_status()
            img = Image.open(io.BytesIO(response.content))
            prompt = "Descreve esta imagem de forma concisa e objetiva, no contexto de um manual de software. Se houver texto visível, transcreve-o."
            response = self.llm_model.generate_content([prompt, img])
            return response.text
        except Exception as e:
            logger.error(f"Erro ao processar a imagem {image_url}: {e}")
            return "[ERRO AO GERAR DESCRIÇÃO DA IMAGEM]"

    def scrape(self):

        try:
            logger.info(f"A aceder à página: {self.WIKI_URL}")
            self.driver.get(self.WIKI_URL)
            logger.info(f"Título da página carregada: '{self.driver.title}'")


            logger.info("A aguardar pela visibilidade do elemento 'div#mw-content-text'...")
            WebDriverWait(self.driver, 30).until(
                EC.visibility_of_element_located((By.ID, "mw-content-text"))
            )
            logger.info("Elemento de conteúdo encontrado e visível. A página foi carregada.")

            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            sections = self.extract_sections(soup)

            if not sections:
                logger.warning("Nenhuma secção foi extraída da página.")
                return

            logger.info(f"Foram extraídas {len(sections)} secções. A gerar PDFs...")
            for section in sections:
                self.pdf_generator.generate_pdf(section)

        except TimeoutException:
            logger.error("ERRO: O tempo de espera esgotou. A página demorou muito a carregar ou o elemento 'div#mw-content-text' não ficou visível.")
            logger.error("Verifique a sua ligação à internet. Se o problema persistir, o site pode estar em baixo ou ter alterado a sua estrutura.")
        except Exception as e:
            logger.error(f"Ocorreu um erro inesperado durante o scraping: {e}", exc_info=True)
        finally:
            if self.driver:
                logger.info("A fechar o driver do Selenium.")
                self.driver.quit()

    def extract_sections(self, soup: BeautifulSoup) -> List[WikiSection]:

        content_area = soup.find('div', id='mw-content-text')
        if not content_area:
            logger.error("Não foi possível encontrar a área de conteúdo principal ('div#mw-content-text').")
            return []

        titles = content_area.find_all('h2')
        extracted_sections = []
        for i, title_tag in enumerate(titles):
            title_span = title_tag.find('span', class_='mw-headline')
            title_text = title_span.get_text(strip=True) if title_span else title_tag.get_text(strip=True)
            if title_text.lower() in ['conteúdo', 'índice', 'contents']:
                continue

            logger.info(f"A processar secção: '{title_text}'")
            content_parts = []

            for sibling in title_tag.find_next_siblings():
                if sibling.name == 'h2':
                    break
                if not isinstance(sibling, Tag):
                    continue


                image_link = sibling.find('a', class_='image')

                if image_link:

                    img_tag = image_link.find('img')
                    if img_tag and img_tag.get('src'):
                        absolute_img_url = urljoin(self.WIKI_URL, img_tag['src'])


                        print(f"  [DEBUG] Imagem encontrada! URL: {absolute_img_url}")

                        description = self.get_image_description(absolute_img_url)
                        content_parts.append(f"\n[IMAGEM: {description}]\n")


                    caption = sibling.find('div', class_='thumbcaption')
                    if caption:
                        content_parts.append(f"Legenda: {caption.get_text(strip=True)}")

                else:

                    text = sibling.get_text(strip=True)
                    if text:


                        if sibling.name in ['ul', 'ol']:
                            list_items = "\n".join([f"- {li.get_text(strip=True)}" for li in sibling.find_all('li')])
                            content_parts.append(list_items)
                        elif sibling.name in ['h3', 'h4', 'h5']:
                            content_parts.append(f"\n--- {text} ---\n")
                        else:
                            content_parts.append(text)

            full_content = "\n\n".join(content_parts)
            if full_content:
                section = WikiSection(
                    title=title_text,
                    content=full_content,
                    url=self.WIKI_URL,
                    date=datetime.now().strftime("%Y-%m-%d")
                )
                extracted_sections.append(section)
        return extracted_sections


if __name__ == "__main__":
    OUTPUT_DIRECTORY = "wiki_koha_pdfs"
    scraper = KohaWikiScraper(output_dir=OUTPUT_DIRECTORY)
    scraper.scrape()
    logger.info("Processo de scraping concluído.")