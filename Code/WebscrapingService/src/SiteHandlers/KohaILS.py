import os
import io
import logging
import re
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

    def _sanitize_filename(self, source_info: str) -> str:
        """Cria um nome de ficheiro seguro a partir de um URL ou nome de ficheiro."""
        try:
            # Tenta obter o nome a partir do URL
            if source_info.startswith("http"):
                filename = os.path.splitext(source_info.split('/')[-1])[0]
            else: # Ou do nome do ficheiro local
                filename = os.path.splitext(source_info)[0]

            filename = re.sub(r'[^a-zA-Z0-9_-]', '', filename)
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
        # --- ALTERAÇÃO: Adicionar cor de link e usar 'source_url' ---
        pdf.set_text_color(0, 0, 255) # Cor azul para o link
        pdf.cell(0, 10, f"Fonte Original: {data['source_url']}", 0, 1, 'C', link=data['source_url'])
        pdf.set_text_color(0, 0, 0) # Resetar para preto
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
                pdf.cell(0, 10, "Descrição Visual da Página (Traduzida):", 0, 1)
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
    def __init__(self, pdf_path: str, source_url: str):
        self.pdf_path = pdf_path
        self.source_url = source_url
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

        # --- FUNÇÃO DE TRADUÇÃO DEDICADA ---
    def _translate_text(self, text: str) -> str:
        """Usa a LLM para traduzir um bloco de texto para Português de Portugal."""
        if not self.llm_model or not text.strip():
            return text  # Retorna o texto original se não houver modelo ou se o texto estiver vazio

        try:
            logger.info(f"  A traduzir texto (primeiras 50 letras): '{text[:50].strip().replace('\n', ' ')}...'")
            # Prompt específico para tradução
            prompt = f"Traduza o seguinte texto para Português de Portugal. Mantenha a formatação original, como parágrafos e listas, intacta:\n\n---\n\n{text}"
            response = self.llm_model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Erro durante a tradução: {e}")
            return f"[ERRO NA TRADUÇÃO] {text}"

    def _get_page_visual_description(self, image: Image.Image) -> str:
        """Gera a descrição visual de uma página e depois traduz essa descrição."""
        if not self.llm_model: return "[LLM não configurada]"
        try:
            # Passo 1: Gerar a descrição na língua nativa do modelo (Inglês) para melhor qualidade
            prompt_describe = "This is an image of a full document page. Describe its visual content in a structured way. If there are images or screenshots, describe what they show. Transcribe any prominent text."
            response = self.llm_model.generate_content([prompt_describe, image])
            english_description = response.text

            # Passo 2: Traduzir a descrição gerada usando a nossa função dedicada
            portuguese_description = self._translate_text(english_description)

            return portuguese_description
        except Exception as e:
            return f"[ERRO AO GERAR DESCRIÇÃO VISUAL: {e}]"

    def process_pdf(self):
        if not self.llm_model: return None
        if not os.path.exists(self.pdf_path):
            logger.error(f"Ficheiro não encontrado: {self.pdf_path}")
            return None

        processed_pages = []
        try:
            pdf_document = fitz.open(self.pdf_path)
            logger.info(f"O PDF '{os.path.basename(self.pdf_path)}' tem {len(pdf_document)} páginas. A iniciar o processamento...")

            for page_num in range(len(pdf_document)):
                page = pdf_document.load_page(page_num)
                current_page_number = page_num + 1
                logger.info(f"A processar página {current_page_number}...")

                # 1. Extrai o texto original
                original_text = page.get_text("text").strip()

                # --- ALTERAÇÃO PRINCIPAL: Traduzir o texto da página ---
                # 2. Chama a função de tradução para o texto extraído
                translated_text = self._translate_text(original_text)

                # 3. Processa a imagem da página (que já inclui tradução na sua função)
                image_descriptions = []
                pix = page.get_pixmap(dpi=150)
                img_bytes = pix.tobytes("png")
                pil_image = Image.open(io.BytesIO(img_bytes))
                logger.info(f"  A gerar e traduzir descrição visual para a página {current_page_number}...")
                description = self._get_page_visual_description(pil_image)
                image_descriptions.append(description)

                # 4. Guarda o texto JÁ TRADUZIDO nos resultados
                processed_pages.append({
                    "page_number": current_page_number,
                    "text_content": translated_text,
                    "image_descriptions": image_descriptions
                })

            pdf_document.close()
            return {"source_url": self.source_url, "pages": processed_pages}
        except Exception as e:
            logger.error(f"Ocorreu um erro ao processar o ficheiro PDF: {e}")
            return None


if __name__ == "__main__":
    # --- ALTERAÇÃO 3: Definimos o caminho local E o URL de origem ---
    LOCAL_PDF_PATH = "fulltext.pdf"
    PDF_SOURCE_URL = "https://digitalcommons.unl.edu/cgi/viewcontent.cgi?params=/context/libphilprac/article/15319/&path_info=auto_convert.pdf"
    OUTPUT_DIRECTORY = "output_Koha_ILS_pdfs"

    processor = PdfProcessor(pdf_path=LOCAL_PDF_PATH, source_url=PDF_SOURCE_URL)
    results = processor.process_pdf()

    if results:
        report_generator = PdfReportGenerator(output_dir=OUTPUT_DIRECTORY)
        report_generator.generate_report(results)
        print(f"\n--- Processo concluído. Verifique o ficheiro na pasta '{OUTPUT_DIRECTORY}'. ---")
    else:
        print("\nNão foi possível processar o PDF.")