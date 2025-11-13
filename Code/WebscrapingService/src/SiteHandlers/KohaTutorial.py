import os
import io
import logging
import re
import requests
import fitz  # PyMuPDF
from PIL import Image
import google.generativeai as genai
from fpdf import FPDF
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("PdfProcessor")


class PdfReportGenerator:
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logger.info(f"Diretório de saída '{self.output_dir}' criado.")

    def _sanitize_filename(self, url: str) -> str:
        try:
            # Pega na última parte do URL e remove qualquer extensão existente
            filename = os.path.splitext(url.split('/')[-1])[0]
            # Remove caracteres inválidos
            filename = re.sub(r'[^a-zA-Z0-9_-]', '', filename)
            # Garante que não está vazio e adiciona a extensão .pdf
            if not filename: filename = "pdf_report"
            return f"processed_{filename}.pdf"
        except:
            return "processed_pdf_report.pdf"

    def generate_report(self, data: dict):
        font_path = 'DejaVuSans.ttf'
        if not os.path.exists(font_path):
            logger.error(f"ERRO CRÍTICO: Ficheiro da fonte '{font_path}' não encontrado.")
            return

        pdf = FPDF()
        pdf.add_font('DejaVu', '', font_path, uni=True)
        pdf.add_page()
        pdf.set_font('DejaVu', size=16)
        pdf.cell(0, 10, 'Relatório de Conteúdo do PDF', 0, 1, 'C')
        pdf.set_font('DejaVu', size=10)
        pdf.set_text_color(0, 0, 255)
        pdf.cell(0, 10, f"Fonte Original: {data['source_url']}", 0, 1, 'C')
        pdf.set_text_color(0, 0, 0)
        pdf.ln(10)

        for page_data in data['pages']:
            pdf.set_font('DejaVu', size=14)
            pdf.cell(0, 10, f"--- Página {page_data['page_number']} ---", 0, 1)
            pdf.ln(5)
            pdf.set_font('DejaVu', size=12)
            pdf.multi_cell(0, 8, page_data['text_content'] if page_data['text_content'] else "Nenhum texto encontrado.")
            pdf.ln(5)
            if page_data['image_descriptions']:
                pdf.set_font('DejaVu', size=12)
                pdf.cell(0, 10, "Descrição Visual da Página Completa:", 0, 1)
                pdf.ln(2)
                pdf.set_font('DejaVu', size=10)
                for desc in page_data['image_descriptions']:
                    pdf.multi_cell(0, 6, f"  - {desc}")
                    pdf.ln(2)
            pdf.ln(10)

        filepath = os.path.join(self.output_dir, self._sanitize_filename(data['source_url']))
        try:
            pdf.output(filepath)
            logger.info(f"SUCESSO: Relatório em PDF guardado com sucesso em '{filepath}'")
        except Exception as e:
            logger.error(f"FALHA: Não foi possível guardar o relatório em PDF: {e}")


class PdfProcessor:
    def __init__(self, pdf_url: str):
        self.pdf_url = pdf_url
        self.llm_model = self._setup_llm()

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

    def _download_pdf(self) -> bytes:
        try:
            logger.info(f"A descarregar o PDF de: {self.pdf_url}")
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get(self.pdf_url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.content
        except requests.exceptions.RequestException as e:
            logger.error(f"Falha ao descarregar o PDF: {e}")
            return None

    def _get_page_visual_description(self, image: Image.Image) -> str:
        if not self.llm_model: return "[LLM não configurada]"
        try:
            prompt = "Esta é uma imagem de uma página inteira de um documento. Descreve o seu conteúdo visual de forma estruturada. Se houver imagens ou screenshots, descreve o que elas mostram. Transcreve qualquer texto importante que seja proeminente."
            response = self.llm_model.generate_content([prompt, image])
            return response.text
        except Exception as e:
            return f"[ERRO AO GERAR DESCRIÇÃO VISUAL: {e}]"

    def process_pdf(self):
        if not self.llm_model: return None
        pdf_content = self._download_pdf()
        if not pdf_content: return None
        processed_pages = []
        try:
            pdf_document = fitz.open(stream=pdf_content, filetype="pdf")
            logger.info(f"O PDF tem {len(pdf_document)} páginas. A iniciar o processamento...")
            for page_num in range(len(pdf_document)):
                page = pdf_document.load_page(page_num)
                current_page_number = page_num + 1
                logger.info(f"A processar página {current_page_number}...")

                # Extrai o texto normal
                page_text = page.get_text("text")
                image_descriptions = []

                # --- LÓGICA DE IMAGEM ATUALIZADA ---
                # Renderiza a página inteira como uma imagem (pixmap)
                # O zoom=2 aumenta a resolução para melhor qualidade (200% do tamanho)
                pix = page.get_pixmap(dpi=150)
                img_bytes = pix.tobytes("png") # Converte para bytes de uma imagem PNG
                pil_image = Image.open(io.BytesIO(img_bytes))

                logger.info(f"  A gerar descrição visual para a página {current_page_number}...")
                description = self._get_page_visual_description(pil_image)
                image_descriptions.append(description)

                processed_pages.append({
                    "page_number": current_page_number,
                    "text_content": page_text.strip(),
                    "image_descriptions": image_descriptions
                })
            pdf_document.close()
            return {"source_url": self.pdf_url, "pages": processed_pages}
        except Exception as e:
            logger.error(f"Ocorreu um erro ao processar o ficheiro PDF: {e}")
            return None

if __name__ == "__main__":
    PDF_URL = "https://www.fmh.ulisboa.pt/servicos/biblioteca/tutoriais/1761-tutorial-koha/file"
    OUTPUT_DIRECTORY = "output_pdfs"

    processor = PdfProcessor(pdf_url=PDF_URL)
    results = processor.process_pdf()

    if results:
        report_generator = PdfReportGenerator(output_dir=OUTPUT_DIRECTORY)
        report_generator.generate_report(results)
        print(f"\n--- Processo concluído. Verifique o ficheiro na pasta '{OUTPUT_DIRECTORY}'. ---")
    else:
        print("\nNão foi possível processar o PDF.")