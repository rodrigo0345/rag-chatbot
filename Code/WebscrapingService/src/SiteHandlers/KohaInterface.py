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
import time
import json
from typing import Optional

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
    def __init__(self, pdf_url: str, output_dir: str = "output_Koha_Interface_pdfs"):
        self.pdf_url = pdf_url
        self.output_dir = output_dir
        self.checkpoint_file = os.path.join(output_dir, "checkpoint.json")
        self.llm_model = self._setup_llm()
        self._ensure_output_dir()

    def _ensure_output_dir(self):
        os.makedirs(self.output_dir, exist_ok=True)

    def _load_checkpoint(self) -> dict:
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {"last_processed_page": 0, "completed_pages": [], "source_url": self.pdf_url}

    def _save_checkpoint(self, last_page: int, completed: list):
        data = {
            "last_processed_page": last_page,
            "completed_pages": [p["page_number"] for p in completed],
            "source_url": self.pdf_url,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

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
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            }
            response = requests.get(self.pdf_url, headers=headers, timeout=60, allow_redirects=True)
            response.raise_for_status()
            return response.content
        except requests.exceptions.RequestException as e:
            logger.error(f"Falha ao descarregar o PDF: {e}")
            return None

    def _get_llm_response(self, prompt_parts: list, max_retries: int = 5) -> Optional[str]:
        if not self.llm_model:
            return "[LLM não configurada]"

        for attempt in range(max_retries):
            try:
                detailed_prompt = (
                    "Você é um tradutor especializado em extrair e traduzir texto para o português de Portugal (pt-PT), "
                    "com foco em precisão absoluta para uso em um sistema RAG de um bot de help-desk. "
                    "Sua tarefa é processar entradas que podem incluir texto puro ou imagens contendo texto.\n\n"
                    "Regras estritas:\n"
                    "- Traduza TODO o texto fornecido ou extraído das imagens para o português de Portugal (pt-PT), "
                    "mantendo o significado original, tom neutro e estrutura lógica. "
                    "Use vocabulário e ortografia europeus (ex.: \"cor\" em vez de \"color\", "
                    "\"computador\" em vez de variações brasileiras, mas priorize pt-PT padrão).\n"
                    "- Para imagens: Extraia TODO o texto visível de forma precisa, incluindo títulos, legendas, "
                    "botões, menus ou qualquer conteúdo legível. Ignore elementos não textuais como imagens puras sem texto.\n"
                    "- NÃO adicione explicações, comentários, introduções ou conteúdo extra. "
                    "O output deve ser apenas o texto traduzido, sem nada mais.\n"
                    "- Se houver múltiplos itens (texto + imagens), processe cada um separadamente e rotule-os claramente "
                    "(ex.: \"Texto Original Traduzido:\", \"Texto da Imagem 1 Traduzido:\").\n"
                    "- Mantenha a formatação original o mais fiel possível: listas como listas, parágrafos como parágrafos, "
                    "tabelas como tabelas em markdown.\n"
                    "- Se o texto original estiver em português (qualquer variante), corrija apenas para pt-PT padrão "
                    "sem alterar o significado.\n"
                    "- Em caso de texto ilegível em imagens, indique \"Texto ilegível\" e não invente nada.\n"
                    "- Output final em formato simples e parseável: Use markdown para estrutura, mas evite excesso.\n\n"
                    "Responda apenas com o conteúdo traduzido, seguindo as regras acima.Responda apenas com o conteúdo traduzido, seguindo as regras acima.\n"
                )
                final_prompt = [detailed_prompt] + prompt_parts
                response = self.llm_model.generate_content(final_prompt)
                return response.text


            except Exception as e:
                error_msg = str(e).lower()
                if '429' in error_msg or 'quota' in error_msg:
                    wait = (2 ** attempt) + 5  # backoff exponencial
                    logger.warning(f"Quota excedida. A aguardar {wait}s antes de tentar novamente... (tentativa {attempt + 1})")
                    time.sleep(wait)
                    continue
                else:
                    logger.error(f"Erro na LLM: {e}")
                    return f"[ERRO: {e}]"

        logger.error(f"FALHOU: A LLM falhou após {max_retries} tentativas.")
        return None


    def process_pdf(self):
        if not self.llm_model:
            return None

        pdf_content = self._download_pdf()
        if not pdf_content:
            return None

        pdf_document = fitz.open(stream=pdf_content, filetype="pdf")
        total_pages = len(pdf_document)
        logger.info(f"PDF com {total_pages} páginas.")

        checkpoint = self._load_checkpoint()
        start_page = checkpoint.get("last_processed_page", 0)

        processed_pages = []
        cache_dir = os.path.join(self.output_dir, "page_cache")
        os.makedirs(cache_dir, exist_ok=True)

        for page_to_load in range(1, start_page + 1):
            cache_file = os.path.join(cache_dir, f"page_{page_to_load}.json")
            if os.path.exists(cache_file):
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        page_data = json.load(f)
                    processed_pages.append(page_data)
                except Exception as e:
                    logger.error(f"Falha ao carregar a página {page_to_load} do cache: {e}")

        processed_pages.sort(key=lambda p: p['page_number'])

        try:
            for page_num in range(start_page, total_pages):
                page = pdf_document.load_page(page_num)
                current_page_number = page_num + 1
                logger.info(f"Processando página {current_page_number}/{total_pages}...")

                cache_file = os.path.join(cache_dir, f"page_{current_page_number}.json")
                if os.path.exists(cache_file):
                    logger.info(f"  Carregando página {current_page_number} do cache...")
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        page_data = json.load(f)
                    processed_pages.append(page_data)
                    self._save_checkpoint(page_num + 1, processed_pages)
                    continue

                original_text = page.get_text("text").strip()
                translated_text = None
                if original_text:
                    logger.info(f"  Traduzindo texto da página {current_page_number}...")
                    translated_text = self._get_llm_response([original_text])

                logger.info(f"  Gerando descrição visual da página {current_page_number}...")
                pix = page.get_pixmap(dpi=130)
                img_bytes = pix.tobytes("png")
                pil_image = Image.open(io.BytesIO(img_bytes))
                visual_description = self._get_llm_response([pil_image])

                if not translated_text and not visual_description:
                    logger.error(f"  PÁGINA FALHOU COMPLETAMENTE: Nenhum conteúdo obtido para a página {current_page_number}. O checkpoint NÃO será avançado.")
                    continue

                page_data = {
                    "page_number": current_page_number,
                    "text_content": translated_text or "Nenhum texto encontrado.",
                    "image_descriptions": [visual_description] if visual_description else []
                }

                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump(page_data, f, indent=2, ensure_ascii=False)

                processed_pages.append(page_data)
                self._save_checkpoint(page_num + 1, processed_pages)
                logger.info(f"  Página {current_page_number} concluída e guardada.")

                time.sleep(3)

            pdf_document.close()
            return {"source_url": self.pdf_url, "pages": processed_pages}

        except KeyboardInterrupt:
            logger.warning("Processo interrompido pelo utilizador. Checkpoint guardado.")
            self._save_checkpoint(page_num + 1 if 'page_num' in locals() else start_page, processed_pages)
            return {"source_url": self.pdf_url, "pages": processed_pages}
        except Exception as e:
            logger.error(f"Erro crítico: {e}")
            self._save_checkpoint(page_num + 1 if 'page_num' in locals() else start_page, processed_pages)
            return None

if __name__ == "__main__":
    PDF_URL = "http://reposit.library.du.ac.bd:8080/xmlui/bitstream/handle/123456789/2348/1%20(4).pdf?sequence=1&isAllowed=y"
    OUTPUT_DIRECTORY = "output_Koha_Interface_pdfs"

    processor = PdfProcessor(pdf_url=PDF_URL, output_dir=OUTPUT_DIRECTORY)
    results = processor.process_pdf()

    if results and results.get("pages"):
        report_generator = PdfReportGenerator(output_dir=OUTPUT_DIRECTORY)
        report_generator.generate_report(results)
        print(f"\nSUCESSO! Relatório gerado em '{OUTPUT_DIRECTORY}'")
    else:
        print("\nProcessamento falhou ou não há páginas.")