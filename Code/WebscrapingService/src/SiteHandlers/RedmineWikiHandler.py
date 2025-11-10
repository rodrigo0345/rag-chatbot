"""
Redmine Wiki Documentation Handler - API-Based
Uses Redmine's JSON API for wiki pages: https://www.redmine.org/projects/redmine/wiki/{page}.json
Follows ALL patterns from RedmineApiHandler: checkpoints, existing PDFs, rate limiting, etc.
"""

import json
import time
import requests
import os
import re
from pathlib import Path
from datetime import datetime
from logging import Logger
from typing import List, Optional, Set, Dict
from urllib.parse import urljoin
from io import BytesIO
import random
import tempfile

from bs4 import BeautifulSoup
from PIL import Image
import google.generativeai as genai
from langdetect import detect, LangDetectException

# NEW: Textile parsing
try:
    import textile
    TEXTILE_SUPPORT = True
except ImportError:
    TEXTILE_SUPPORT = False

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue, IssueType


class QuotaExhaustedException(Exception):
    """Raised when Gemini API quota is exhausted."""
    pass


class GeminiImageDescriber:
    """Handles image description using Gemini Vision API (FULL VERSION from RedmineApiHandler)."""
    
    # Copy ALL constants from RedmineApiHandler
    SUPPORTED_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.heic', '.heif', '.gif', '.bmp'}
    
    MODEL_TIERS = {
        'gemini-2.5-flash-image': (3, 120, 15),
        'gemini-2.5-pro': (3, 100, 2),
        'gemini-2.5-flash': (2, 100, 15),
        'gemini-2.0-flash': (1, 150, 20),
        'gemini-2.5-flash-lite': (1, 100, 15),
    }
    
    PREFERRED_VISION_MODELS = [
        'gemini-2.5-flash-image',
        'gemini-2.5-pro',
        'gemini-2.5-flash',
        'gemini-2.0-flash',
        'gemini-2.5-flash-lite',
    ]
    
    def __init__(self, logger: Logger):
        """Initialize Gemini Vision API handler."""
        self._logger = logger
        self._model = None
        self._current_model_name = None
        self._failed_models = set()
        self._all_quotas_exhausted = False
        self._last_request_time = 0
        self._current_rpm_limit = 15
        
        api_key = os.getenv('GEMINI_KEY')
        if not api_key:
            self._logger.warning("GEMINI_KEY not found - image descriptions disabled")
            self._all_quotas_exhausted = True
            return
        
        try:
            genai.configure(api_key=api_key)
            self._logger.info("🔍 Gemini API initialized for image descriptions")
        except Exception as e:
            self._logger.error(f"Failed to initialize Gemini: {e}")
            self._all_quotas_exhausted = True
    
    def select_model_for_image_count(self, image_count: int) -> bool:
        """Select Gemini model for processing, cycling through available models."""
        if self._all_quotas_exhausted:
            return False
        
        for model_name in self.PREFERRED_VISION_MODELS:
            if model_name in self._failed_models:
                continue
            
            try:
                self._model = genai.GenerativeModel(model_name)
                self._current_model_name = model_name
                tier_info = self.MODEL_TIERS.get(model_name, (0, 0, 15))
                self._current_rpm_limit = tier_info[2] if len(tier_info) > 2 else 15
                self._logger.info(f"✅ Selected model {model_name} (RPM: {self._current_rpm_limit})")
                return True
            except Exception as e:
                self._logger.warning(f"Failed to select {model_name}: {e}")
                self._failed_models.add(model_name)
        
        self._all_quotas_exhausted = True
        self._logger.warning("⚠️ All Gemini model quotas exhausted")
        return False
    
    def describe_images(self, image_infos: List[Dict]) -> List[str]:
        """Describe multiple images in a single batched Gemini call."""
        if not self._model or self._all_quotas_exhausted:
            if not self.select_model_for_image_count(len(image_infos)):
                raise QuotaExhaustedException("All Gemini Vision model quotas exhausted")
        
        # Rate limiting
        if self._last_request_time > 0:
            safe_rpm = max(1, self._current_rpm_limit - 1)
            min_interval = 60.0 / safe_rpm
            current_time = time.time()
            time_since_last = current_time - self._last_request_time
            if time_since_last < min_interval:
                time.sleep(min_interval - time_since_last)
        
        self._last_request_time = time.time()
        
        try:
            # Download and prepare images
            images = []
            image_contexts = []
            valid_image_infos = []  # Track which original infos were processed
            
            for idx, info in enumerate(image_infos, 1):
                try:
                    response = requests.get(info['url'], timeout=30)
                    response.raise_for_status()
                    
                    # NEW: Wrap PIL.Image.open in try-catch for unsupported formats
                    try:
                        image = Image.open(BytesIO(response.content))
                        if image.mode != 'RGB':
                            image = image.convert('RGB')
                        images.append(image)
                        
                        # Build per-image context
                        context_parts = []
                        context = info.get('context', {})
                        if context.get('alt'):
                            context_parts.append(f"Alt text: {context['alt']}")
                        if context.get('title'):
                            context_parts.append(f"Title: {context['title']}")
                        
                        metadata = " | ".join(context_parts) if context_parts else "No metadata"
                        image_contexts.append({
                            'number': idx,
                            'filename': info['filename'],
                            'metadata': metadata
                        })
                        valid_image_infos.append(info)
                    
                    except Exception as pil_error:
                        # PIL can't read this image - just log and skip it entirely
                        self._logger.warning(
                            f"Skipping unsupported image {info['filename']}: {pil_error}"
                        )
                        # Remove the image tag from HTML if available
                        if 'tag' in info and info['tag']:
                            info['tag'].decompose()  # Remove from soup entirely
                
                except requests.exceptions.RequestException as req_error:
                    self._logger.warning(f"Skipping image {info['filename']} - download failed: {req_error}")
                    # Remove the image tag from HTML if available
                    if 'tag' in info and info['tag']:
                        info['tag'].decompose()
            
            # If ALL images failed to load, just return empty list
            if not images:
                self._logger.warning("All images failed to load - continuing without images")
                return []
            
            # Build prompt
            is_single = len(image_contexts) == 1
            prompt = self._build_prompt(image_contexts, is_single)
            
            # Prepare content list
            content = [prompt] + images
            
            # Call Gemini
            response = self._model.generate_content(content)
            
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback.block_reason:
                raise QuotaExhaustedException("Images blocked by Gemini safety filters")
            
            raw_text = response.text.strip()
            
            # Parse the response
            descriptions = self._parse_descriptions(raw_text, len(image_contexts), is_single)
            
            # Validate count matches VALID images only
            if len(descriptions) != len(image_contexts):
                self._logger.warning(
                    f"Mismatched descriptions: expected {len(image_contexts)}, "
                    f"got {len(descriptions)}. Raising exception."
                )
                raise QuotaExhaustedException("Gemini output missing or malformed")
            
            return descriptions
            
        except Exception as e:
            error_msg = str(e)
            # NEW: Don't treat PIL errors as quota issues - just skip the images!
            if 'cannot identify image file' in error_msg or 'PIL' in error_msg:
                self._logger.warning(f"PIL image format error, skipping all images: {e}")
                return []  # Return empty list - no error descriptions
            
            if '429' in error_msg or 'quota' in error_msg.lower() or 'Resource has been exhausted' in error_msg:
                self._logger.warning(f"⚠️ Quota exceeded for {self._current_model_name}")
                self._failed_models.add(self._current_model_name)
                self._model = None
                if self.select_model_for_image_count(len(image_infos)):
                    self._logger.info(f"🔄 Retrying with next model: {self._current_model_name}")
                    return self.describe_images(image_infos)
                else:
                    raise QuotaExhaustedException("All Gemini Vision model quotas exhausted")
            else:
                raise QuotaExhaustedException(f"Failed to describe images: {e}")
    
    def _build_prompt(self, image_contexts: List[Dict], is_single: bool) -> str:
        """Build the Gemini prompt for image description."""
        
        if is_single:
            ctx = image_contexts[0]
            context_section = f"IMAGE TO ANALYZE:\nFilename: {ctx['filename']}\nMetadata: {ctx['metadata']}"
            num_str = "this image"
            output_example = """[Image:
Type: [Screenshot | Diagram | Code Snippet | Error Log | Text Block | Other]
Text: [Extract ALL visible text verbatim. Use "||" to separate distinct text blocks or lines. If no text, write "None".]
Summary: [A 1-2 sentence technical description of what the image shows.]
]"""
        else:
            context_lines = ["IMAGES TO ANALYZE:"]
            for ctx in image_contexts:
                context_lines.append(f"\nImage{ctx['number']}: {ctx['filename']}")
                context_lines.append(f"  Metadata: {ctx['metadata']}")
            context_section = "\n".join(context_lines)
            num_str = f"each of these {len(image_contexts)} images"
            output_example = f"""[Image1:
Type: [Screenshot | Diagram | Code Snippet | Error Log | Text Block | Other]
Text: [Extract ALL visible text verbatim. Use "||" to separate distinct text blocks or lines. If no text, write "None".]
Summary: [A 1-2 sentence technical description of what the image shows.]
]

[Image2:
Type: [...]
Text: [...]
Summary: [...]
]

[Continue for all {len(image_contexts)} images in the same format]"""

        prompt = f"""You are a specialized OCR and image analysis bot for software development.
{'This image is' if is_single else 'These images are'} from a Redmine documentation wiki page.

{context_section}

TASK: Generate a concise, factual, and structured summary of {num_str}. These summaries will be ingested by a RAG chatbot, so verbatim text extraction is the top priority.

OUTPUT FORMAT (STRICTLY adhere to this format):
{output_example}

IMPORTANT NOTES:
- Extract ALL visible text exactly as it appears
- Use "||" to separate distinct text blocks or lines
- Keep summaries factual and technical
- Focus on what would be useful for debugging/development"""
        return prompt
    
    def _parse_descriptions(self, raw_text: str, expected_count: int, is_single: bool) -> List[str]:
        """Parse image descriptions from Gemini response."""
        descriptions = []

        if is_single:
            match = re.search(r'\[Image:(.*?)\]', raw_text, re.DOTALL)
            if match:
                descriptions.append(f"[Image:{match.group(1).strip()}]")
            else:
                match = re.search(r'\[Image\d*:(.*?)\]', raw_text, re.DOTALL)
                if match:
                    descriptions.append(f"[Image:{match.group(1).strip()}]")
        else:
            blocks = re.split(r'\[Image\d+:', raw_text)
            for block in blocks[1:]:
                end_idx = block.find(']')
                if end_idx != -1:
                    content = block[:end_idx].strip()
                    descriptions.append(f"[Image:{content}]")

        if len(descriptions) < expected_count:
            self._logger.warning(
                f"Gemini returned {len(descriptions)} descriptions, expected {expected_count}. "
                f"Raising QuotaExhaustedException."
            )
            raise QuotaExhaustedException("Gemini output missing or malformed")

        return descriptions


class RedmineWikiHandler:
    """Handles Redmine Wiki documentation via JSON API."""
    
    BASE_URL = "https://www.redmine.org"
    WIKI_API_BASE = "https://www.redmine.org/projects/redmine/wiki"
    USER_GUIDE_PAGE = "user_guide"
    
    TRANSLATION_KEYWORDS = [
        'translation', 'translate', 'i18n', 'l10n', 'language',
        'chinese', 'japanese', 'french', 'german', 'spanish', 'russian',
    ]
    
    # NEW: Content quality thresholds
    MIN_CHARS = 20
    MIN_WORDS = 3
    
    def __init__(
        self,
        logger: Logger,
        output_handler: OutputHandler,
        checkpoint_file: str = "redmine_wiki_checkpoint.json",
        use_checkpoint: bool = True,
        use_gemini: bool = True,
        request_delay: float = 2.0
    ):
        self._logger = logger
        self._output_handler = output_handler
        self._checkpoint_file = checkpoint_file
        self._use_checkpoint = use_checkpoint
        self._request_delay = request_delay
        
        self._processed_pages: Set[str] = set()
        self._page_name_mapping: Dict[str, str] = {}
        self._pdfs_generated_count = 0
        
        # NEW: User-Agent rotation (copy from RedmineApiHandler)
        self._user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        ]
        self._last_ua_rotation = 0
        
        # HTTP session with rotating User-Agent
        self._session = requests.Session()
        self._session.headers.update({
            'Accept': 'application/json',
            'User-Agent': random.choice(self._user_agents),
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        
        # Initialize Gemini
        self._image_describer = None
        if use_gemini:
            self._image_describer = GeminiImageDescriber(logger)
        
        # Load checkpoint & existing PDFs
        if use_checkpoint:
            self._load_checkpoint()
        self._load_existing_pdfs()
    
    def start(self):
        """Main entry point - scrape all wiki pages."""
        self._logger.info("🚀 Starting Redmine Wiki API scraper")
        
        # Get all wiki page names from user guide index
        wiki_pages = self._get_wiki_page_list()
        self._logger.info(f"📋 Found {len(wiki_pages)} wiki pages to process")
        
        # NEW: Report how many will be skipped
        to_skip = sum(1 for page in wiki_pages if page in self._processed_pages)
        to_process = len(wiki_pages) - to_skip
        if to_skip > 0:
            self._logger.info(f"⏭️  Will skip {to_skip} pages (already have PDFs), processing {to_process} new pages")
        
        for idx, page_name in enumerate(wiki_pages, 1):
            # INSTANT CHECK: Skip before any processing
            if page_name in self._processed_pages:
                self._logger.debug(f"⏭️  [{idx}/{len(wiki_pages)}] Skipping {page_name} (PDF exists)")
                continue
            
            self._logger.info(f"📄 [{idx}/{len(wiki_pages)}] Processing: {page_name}")
            
            try:
                self._process_wiki_page(page_name)
                self._processed_pages.add(page_name)
                self._save_checkpoint()
                
                # Rate limiting
                time.sleep(self._request_delay)
                
                # Periodic pauses like RedmineApiHandler
                self._pdfs_generated_count += 1
                if self._pdfs_generated_count % 10 == 0:
                    self._logger.info(f"⏸️  Generated {self._pdfs_generated_count} PDFs - pausing 30s...")
                    time.sleep(30)
            
            except KeyboardInterrupt:
                self._logger.info("⏸️  Interrupted by user")
                self._save_checkpoint()
                break
            except Exception as e:
                self._logger.error(f"Failed to process {page_name}: {e}")
                continue
        
        self._logger.info(f"✅ Finished! Processed {len(self._processed_pages)} wiki pages")
    
    def _get_wiki_page_list(self) -> List[str]:
        """Get list of wiki page names from user guide index - FIXED: Only English pages from main content!"""
        url = f"{self.BASE_URL}/projects/redmine/wiki/{self.USER_GUIDE_PAGE}"
        
        try:
            # For the index page, we need to scrape HTML to get the link list
            response = self._session.get(url, headers={'Accept': 'text/html'}, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # CRITICAL FIX: Only look inside <div class="wiki wiki-page">
            # This excludes sidebar (#sidebar) and header (#header)
            wiki_div = soup.find('div', class_='wiki wiki-page')
            
            if not wiki_div:
                # Fallback: try just class="wiki"
                wiki_div = soup.find('div', class_='wiki')
                if not wiki_div:
                    self._logger.error("Could not find wiki content div")
                    return []
            
            # NEW: Find the "User guide" section specifically
            # Look for <h2>User guide</h2> followed by <ul> lists
            user_guide_heading = wiki_div.find('h2', string=re.compile(r'User guide', re.IGNORECASE))
            
            if not user_guide_heading:
                self._logger.warning("Could not find 'User guide' heading - extracting all links")
                # Fallback to old behavior
                page_names = set()
                for link in wiki_div.find_all('a', class_='wiki-page'):
                    href = link.get('href', '')
                    match = re.search(r'/wiki/([^/\?#]+)$', href)
                    if match:
                        page_name = match.group(1)
                        if not self._is_translation_page_name(page_name):
                            page_names.add(page_name)
                            self._logger.debug(f"Found wiki page: {page_name}")
                
                return sorted(list(page_names))
            
            # NEW: Extract links ONLY from content after "User guide" heading
            # Stop when we hit the next <h2> (like "Administration guide")
            page_names = set()
            current_element = user_guide_heading.find_next_sibling()
            
            while current_element:
                # Stop at next major heading
                if current_element.name == 'h2':
                    break
                
                # Extract links from <ul> lists under this heading
                if current_element.name == 'ul':
                    for link in current_element.find_all('a', class_='wiki-page'):
                        href = link.get('href', '')
                        match = re.search(r'/wiki/([^/\?#]+)$', href)
                        if match:
                            page_name = match.group(1)
                            # NEW: Filter out translation pages by name pattern
                            if not self._is_translation_page_name(page_name):
                                page_names.add(page_name)
                                self._logger.debug(f"Found wiki page: {page_name}")
                            else:
                                self._logger.debug(f"Skipping translation page: {page_name}")
                
                current_element = current_element.find_next_sibling()
            
            self._logger.info(f"📋 Extracted {len(page_names)} unique English wiki pages from User guide section")
            
            return sorted(list(page_names))
        
        except Exception as e:
            self._logger.error(f"Failed to get wiki page list: {e}")
            return []
    
    def _is_translation_page_name(self, page_name: str) -> bool:
        """Check if wiki page is translation-related."""
        title_lower = page_name.lower()
        
        # Common translation prefixes/patterns
        translation_prefixes = [
            'de',  # German (DeRedmineAccounts)
            'fr',  # French (FrRedmineAccounts)
            'es',  # Spanish (EsRedmineAccounts)
            'ja',  # Japanese (JaRedmineAccounts)
            'zh',  # Chinese (ZhRedmineAccounts)
            'ru',  # Russian (RuRedmineAccounts)
            'pt',  # Portuguese (PtRedmineAccounts)
            'it',  # Italian (ItRedmineAccounts)
            'ko',  # Korean (KoRedmineAccounts)
            'cs',  # Czech (CsRedmineAccounts)
            'bg',  # Bulgarian (BgRedmineAccounts)
            'tr',  # Turkish (TrRedmineAccounts)
            'sv',  # Swedish (SvRedmineAccounts)
            'pl',  # Polish (PlRedmineAccounts)
            'nl',  # Dutch (NlRedmineAccounts)
        ]
        
        # Check if page starts with language code (case-insensitive)
        for prefix in translation_prefixes:
            if title_lower.startswith(prefix.lower()) and len(page_name) > len(prefix):
                # Check if next char is uppercase (DeRedmine) or underscore (de_redmine)
                next_char = page_name[len(prefix)]
                if next_char.isupper() or next_char in ['_', '-']:
                    return True
        
        # Also check for explicit translation markers in page name
        if 'translation' in title_lower or 'translated' in title_lower:
            return True
        
        return False
    
    def _process_wiki_page(self, page_name: str):
        """Process a single wiki page using JSON API with robust error handling."""
        url = f"{self.WIKI_API_BASE}/{page_name}.json"
        
        # NEW: Retry logic with exponential backoff (like RedmineApiHandler)
        for attempt in range(3):
            try:
                response = self._session.get(url, timeout=30)
                
                # NEW: Handle HTTP errors explicitly
                if response.status_code in [404, 410]:
                    self._logger.warning(f"Wiki page not found (404/410): {page_name}")
                    self._processed_pages.add(page_name)  # Mark as processed to skip
                    return
                elif response.status_code == 429:
                    wait_time = 30 * (attempt + 1)
                    self._logger.warning(f"Rate limited (429), waiting {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                elif response.status_code in [500, 502, 503, 504]:
                    if attempt < 2:
                        self._logger.warning(f"Server error ({response.status_code}), retrying...")
                        time.sleep(10 * (attempt + 1))
                        continue
                    else:
                        self._logger.error(f"Server error persists for {page_name}, skipping")
                        return
                
                response.raise_for_status()
                data = response.json()
                
                wiki_page = data.get('wiki_page', {})
                if not wiki_page:
                    self._logger.warning(f"No wiki_page data for {page_name}")
                    return
                
                # Extract fields
                title = wiki_page.get('title', page_name)
                text = wiki_page.get('text', '')
                version = wiki_page.get('version', 1)
                updated_on = wiki_page.get('updated_on', datetime.now().isoformat())[:10]
                
                # NEW: Content quality checks (like RedmineApiHandler)
                if not text or len(text.strip()) < self.MIN_CHARS:
                    self._logger.warning(f"Wiki page {page_name} has too little content (<{self.MIN_CHARS} chars)")
                    self._processed_pages.add(page_name)  # Mark as processed
                    return
                
                if len(text.split()) < self.MIN_WORDS:
                    self._logger.warning(f"Wiki page {page_name} has too few words (<{self.MIN_WORDS})")
                    self._processed_pages.add(page_name)
                    return
                
                # NEW: Language detection
                if not self._contains_roman_letters(text) and not self._contains_roman_letters(title):
                    self._logger.info(f"📝 Skipping wiki page {page_name} - no Roman letters")
                    return
                
                if not (self._is_english(text) or self._is_english(title)):
                    self._logger.info(f"📝 Skipping wiki page {page_name} - not English")
                    return
                
                # NEW: Skip translation pages
                if self._is_translation_page(title, text):
                    self._logger.info(f"📝 Skipping wiki page {page_name} - translation page")
                    self._processed_pages.add(page_name)
                    return
                
                # NEW: Process content (textile/markdown → readable text)
                try:
                    content = self._process_wiki_content(text, page_name, wiki_page)
                except QuotaExhaustedException as e:
                    # CRITICAL: Don't mark as processed if Gemini fails!
                    self._logger.warning(f"⚠️ Gemini quota exhausted for {page_name}: {e}")
                    return  # Don't mark as processed - retry later
                
                # NEW: Process attachments (if any)
                attachments = wiki_page.get('attachments', [])
                if attachments:
                    try:
                        attachments_text = self._process_wiki_attachments(attachments, page_name)
                        if attachments_text:
                            content += f"\n\n{attachments_text}"
                    except QuotaExhaustedException as e:
                        # CRITICAL: Don't mark as processed if Gemini fails!
                        self._logger.warning(f"⚠️ Gemini quota exhausted processing attachments for {page_name}: {e}")
                        return  # Don't mark as processed - retry later
                
                # Build FormattedIssue
                page_url = f"{self.BASE_URL}/projects/redmine/wiki/{page_name}"
                
                # NEW: Escape XML chars (like RedmineApiHandler)
                title_escaped = self._escape_xml(title)
                
                # BETTER FORMAT: Put metadata in question, full content in answer
                metadata_parts = [
                    f"Page: {page_name}",
                    f"Version: {version}",
                    f"Last Updated: {updated_on}",
                    f"URL: {page_url}"
                ]
                metadata_text = "\n".join(metadata_parts)
                
                formatted_doc = FormattedIssue(
                    title=f"Redmine Documentation: {title_escaped}",
                    url=page_url,
                    question=metadata_text,  # Just metadata
                    answer=content,          # Full content with inline images
                    date=datetime.now().strftime("%Y-%m-%d"),
                    type=IssueType.DOCUMENTATION
                )
                
                # Generate PDF
                sanitized_name = self._sanitize_filename(page_name)
                prefix = f"wiki_{sanitized_name}_"
                
                # NEW: Store mapping for better PDF matching
                self._page_name_mapping[sanitized_name] = page_name
                
                self._output_handler.generate_report([formatted_doc], prefix)
                self._logger.info(f"✅ Generated PDF for: {page_name}")
                
                # NEW: Rate limiting pauses (multiple tiers like RedmineApiHandler)
                self._pdfs_generated_count += 1
                if self._pdfs_generated_count % 25 == 0:
                    self._logger.info(f"⏸️  Generated {self._pdfs_generated_count} PDFs - pausing 60s...")
                    time.sleep(60)
                elif self._pdfs_generated_count % 100 == 0:
                    self._logger.info(f"⏸️  Generated {self._pdfs_generated_count} PDFs - pausing 120s...")
                    time.sleep(120)
                
                break  # Success, exit retry loop
                
            except requests.exceptions.Timeout:
                if attempt < 2:
                    self._logger.warning(f"Timeout for {page_name}, retrying...")
                    time.sleep(5 * (attempt + 1))
                    continue
                else:
                    self._logger.error(f"Timeout persists for {page_name}, skipping")
                    return
            except Exception as e:
                if attempt < 2:
                    self._logger.warning(f"Error processing {page_name} (attempt {attempt+1}/3): {e}")
                    time.sleep(5 * (attempt + 1))
                    continue
                else:
                    self._logger.error(f"Failed to process {page_name} after 3 attempts: {e}")
                    return
    
    def _process_wiki_content(self, text: str, page_name: str, wiki_page: Dict) -> str:
        """Process wiki content: textile/markdown → readable text + image descriptions."""
        
        # STEP 1: Scrape the HTML page to get actual image URLs AND their positions
        page_url = f"{self.BASE_URL}/projects/redmine/wiki/{page_name}"
        
        try:
            # Fetch HTML version of the page
            response = self._session.get(page_url, headers={'Accept': 'text/html'}, timeout=30)
            response.raise_for_status()
            
            # Parse HTML to find images in wiki content
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find the wiki content div
            wiki_div = soup.find('div', class_='wiki wiki-page') or soup.find('div', class_='wiki')
            
            if wiki_div and self._image_describer:
                # Extract all images from wiki div
                image_tags = wiki_div.find_all('img')
                
                if image_tags:
                    self._logger.info(f"📸 Found {len(image_tags)} images in HTML for {page_name}")
                    
                    # Build image info list for Gemini
                    image_infos = []
                    for img_tag in image_tags:
                        img_src = img_tag.get('src', '')
                        if not img_src:
                            continue
                        
                        # Make absolute URL
                        if img_src.startswith('http'):
                            img_url = img_src
                        else:
                            img_src_clean = img_src.lstrip('/')
                            img_url = f"{self.BASE_URL}/{img_src_clean}"
                        
                        # Extract metadata
                        img_alt = img_tag.get('alt', '')
                        img_title = img_tag.get('title', '')
                        
                        context = {}
                        if img_alt:
                            context['alt'] = img_alt
                        if img_title:
                            context['title'] = img_title
                        
                        filename = img_src.split('/')[-1]
                        
                        image_infos.append({
                            'url': img_url,
                            'filename': img_alt or filename,
                            'context': context,
                            'tag': img_tag  # CRITICAL: Keep reference to tag for inline replacement
                        })
                    
                    # Describe all images with Gemini
                    if image_infos:
                        try:
                            descriptions = self._image_describer.describe_images(image_infos)
                            
                            # CRITICAL: Replace <img> tags INLINE (not at end!)
                            for desc, info in zip(descriptions, image_infos):
                                replacement_text = soup.new_string(f"\n[IMAGE: {desc}]\n")
                                info['tag'].replace_with(replacement_text)
                            
                            self._logger.debug(f"Replaced {len(descriptions)} images inline")
                            
                            # Now convert the modified HTML to text (images are already replaced)
                            text = wiki_div.get_text(separator='\n', strip=True)
                        
                        except QuotaExhaustedException:
                            # Quota exhausted - skip this page
                            self._logger.warning(f"Gemini quota exhausted processing images for {page_name}")
                            raise
                else:
                    # No images - just convert HTML to text
                    text = wiki_div.get_text(separator='\n', strip=True)
        
        except QuotaExhaustedException:
            raise
        except Exception as e:
            self._logger.warning(f"Failed to scrape HTML for images on {page_name}: {e}")
            # Fall back to API text content
        
        # STEP 2: If we didn't get text from HTML, use textile conversion on API text
        if TEXTILE_SUPPORT and not wiki_div:
            try:
                html = textile.textile(text)
                soup = BeautifulSoup(html, 'html.parser')
                text = soup.get_text(separator='\n', strip=True)
                self._logger.debug(f"Converted textile to plain text for {page_name}")
            except Exception as e:
                self._logger.warning(f"Failed to parse textile for {page_name}: {e}")
        
        # Escape XML chars
        text = self._escape_xml(text)
        
        return text
    
    def _process_wiki_attachments(self, attachments: List[Dict], page_name: str) -> str:
        """Process wiki page attachments (images, files)."""
        if not attachments:
            return ""
        
        parts = [f"Attachments ({len(attachments)} files):"]
        
        # Collect image attachments for processing
        image_infos = []
        image_metas = []
        
        for att in attachments:
            filename = att.get('filename', 'unknown')
            file_size = f"{att.get('filesize', 0) / 1024:.1f} KB"
            author = att.get('author', {}).get('name', 'Unknown')
            created = att.get('created_on', 'Unknown')[:10]
            content_url = att.get('content_url', '')
            
            # CRITICAL FIX: Properly construct absolute URL
            if content_url:
                if not content_url.startswith('http'):
                    content_url = content_url.lstrip('/')
                    content_url = f"{self.BASE_URL}/{content_url}"
            
            # Process based on type
            if self._is_image_file(filename):
                if self._image_describer and self._image_describer._model:
                    image_infos.append({
                        'url': content_url,
                        'filename': filename,
                        'context': {'alt': filename, 'page': page_name}
                    })
                    image_metas.append({
                        'filename': filename,
                        'size': file_size,
                        'author': author,
                        'date': created
                    })
                    # NEW: Log that we found an image to process
                    self._logger.debug(f"Found image attachment: {filename}")
                else:
                    # NEW: Log why we're not processing this image
                    if not self._image_describer:
                        self._logger.debug(f"Skipping image {filename} - Gemini not initialized")
                    elif not self._image_describer._model:
                        self._logger.debug(f"Skipping image {filename} - No Gemini model available")
                    parts.append(f"- {filename} ({file_size}, by {author} on {created}) [Image - Gemini unavailable]")
            else:
                # Other files - just list
                parts.append(f"- {filename} ({file_size}, by {author} on {created})")
        
        # Process images with Gemini
        if image_infos and self._image_describer:
            # NEW: Log how many images we're about to process
            self._logger.info(f"📸 Processing {len(image_infos)} attachment images for page {page_name}...")
            
            try:
                for idx, (info, meta) in enumerate(zip(image_infos, image_metas), 1):
                    # NEW: Log each image attempt
                    self._logger.debug(f"  [{idx}/{len(image_infos)}] Describing {meta['filename']}...")
                    
                    desc = self._image_describer.describe_image(info['url'], f"From wiki page: {page_name}")
                    
                    if desc:
                        # NEW: Log success
                        self._logger.debug(f"  ✅ Got description for {meta['filename']} ({len(desc)} chars)")
                        parts.append(f"- {meta['filename']} ({meta['size']}, by {meta['author']} on {meta['date']}):\n  {desc}")
                    else:
                        # NEW: Log failure (not an exception, just None return)
                        self._logger.warning(f"  ⚠️ No description returned for {meta['filename']} (Gemini returned None)")
                        parts.append(f"- {meta['filename']} ({meta['size']}, by {meta['author']} on {meta['date']}) [Image - description unavailable]")
            
            except QuotaExhaustedException:
                # CRITICAL: Re-raise to caller so page gets skipped!
                self._logger.warning(f"Gemini quota exhausted while processing attachments for {page_name}")
                raise
            except Exception as e:
                # NEW: More specific error logging
                self._logger.error(f"❌ Failed to describe images on page {page_name}: {type(e).__name__}: {e}")
                
                # Fall back to listing without descriptions
                for meta in image_metas:
                    parts.append(f"- {meta['filename']} ({meta['size']}, by {meta['author']} on {meta['date']}) [Image - processing error]")
        
        elif image_infos and not self._image_describer:
            # NEW: Log if we found images but Gemini is disabled
            self._logger.info(f"Found {len(image_infos)} images on page {page_name} but Gemini is disabled")
        
        return "\n".join(parts) if len(parts) > 1 else ""
    
    def _is_image_file(self, filename: str) -> bool:
        """Check if file is an image."""
        if not filename:
            return False
        ext = filename.lower().rsplit('.', 1)[-1] if '.' in filename else ''
        return ext in ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg']
    
    def _is_translation_page(self, title: str, text: str) -> bool:
        """
        Check if wiki page is translation-related.
        STRICTER: Only skip if CLEARLY a translation page (not just mentions translation).
        """
        title_lower = title.lower()
        
        # Strong indicators in title (these are definitive)
        strong_title_keywords = [
            'translation', 'translated', 'translating',
            'localization', 'internationalization',
        ]
        
        # If title explicitly says it's a translation page, skip it
        if any(keyword in title_lower for keyword in strong_title_keywords):
            return True
        
        # Check if title starts with language code (very strong indicator)
        # But be careful - "Code" in "RedmineCodeHighlighting" isn't a language!
        for prefix in ['de', 'fr', 'es', 'ja', 'zh', 'ru', 'pt', 'it', 'ko', 'cs', 'bg', 'tr', 'sv', 'pl', 'nl']:
            # Must be at start and followed by uppercase or underscore
            if title_lower.startswith(prefix) and len(title) > len(prefix):
                next_char = title[len(prefix)]
                if next_char.isupper() or next_char in ['_', '-']:
                    return True
        
        # NEW: Don't check content text at all! 
        # Pages that MENTION translation aren't necessarily translation pages.
        # This was causing false positives for pages like:
        # - "RedmineAccounts" (mentions account translation features)
        # - "RedmineCodeHighlighting" (mentions code highlighting languages)
        
        return False
    
    def _contains_roman_letters(self, text: str) -> bool:
        """Return True if text contains any Roman alphabet letter (a-z or A-Z)."""
        if not isinstance(text, str):
            return False
        return bool(re.search(r'[a-zA-Z]', text))
    
    def _is_english(self, text: str) -> bool:
        """Detect if the given text is English using langdetect."""
        if not isinstance(text, str) or not text.strip():
            return False
        try:
            lang = detect(text)
            return lang == "en"
        except LangDetectException:
            return False
    
    def _escape_xml(self, text: str) -> str:
        """Escape XML special characters (same as RedmineApiHandler)."""
        if not isinstance(text, str):
            return text
        text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
        return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    
    def _sanitize_filename(self, text: str) -> str:
        """Sanitize text for filename."""
        text = text.lower()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[\s_-]+', '_', text)
        return text[:50]
    
    def _load_checkpoint(self):
        """Load processed pages from checkpoint."""
        path = Path(self._checkpoint_file)
        if not path.exists():
            return
        
        try:
            with open(path, 'r') as f:
                data = json.load(f)
                self._processed_pages = set(data.get('processed_pages', []))
                # NEW: Load page name mapping
                self._page_name_mapping = data.get('page_name_mapping', {})
                self._logger.info(f"📂 Loaded checkpoint: {len(self._processed_pages)} pages processed")
        except Exception as e:
            self._logger.warning(f"Failed to load checkpoint: {e}")
    
    def _save_checkpoint(self):
        """Save checkpoint to file with atomic write (prevents corruption)."""
        if not self._use_checkpoint:
            return
        
        try:
            data = {
                'processed_pages': sorted(list(self._processed_pages)),
                'page_name_mapping': self._page_name_mapping,
                'timestamp': datetime.now().isoformat(),
                'total_processed': len(self._processed_pages)
            }
            
            # NEW: Atomic write (write to temp file, then rename)
            checkpoint_path = Path(self._checkpoint_file)
            temp_path = checkpoint_path.with_suffix('.tmp')
            
            with open(temp_path, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Atomic rename
            temp_path.replace(checkpoint_path)
            
        except Exception as e:
            self._logger.warning(f"Failed to save checkpoint: {e}")
    
    def _load_existing_pdfs(self):
        """Scan for existing PDFs and add to processed set - Works WITHOUT checkpoint!"""
        try:
            output_folder = Path(get_wiki_output_dir())
            
            if not output_folder.exists():
                return
            
            pdf_pattern = "wiki_*_*.pdf"
            existing_pdfs = list(output_folder.glob(pdf_pattern))
            
            loaded_count = 0
            for pdf_path in existing_pdfs:
                # Only count PDFs > 1KB
                size_kb = pdf_path.stat().st_size / 1024
                if size_kb < 1.0:
                    continue
                
                # Extract sanitized name: wiki_redmineaccounts_20251110.pdf → "redmineaccounts"
                match = re.search(r'wiki_([a-z_]+)_\d{8}', pdf_path.name)
                if match:
                    sanitized_name = match.group(1)
                    
                    # 1. Try checkpoint mapping first (if it exists)
                    original_name = self._page_name_mapping.get(sanitized_name)
                    if original_name:
                        self._processed_pages.add(original_name)
                        self._logger.debug(f"Matched {pdf_path.name} → {original_name} (from mapping)")
                        loaded_count += 1
                        continue
                    
                    # 2. ROBUST FIX: Generate ALL possible wiki page name variations
                    # Split by underscore first
                    parts = sanitized_name.split('_')
                    
                    variations = set()
                    
                    # Variation 1: Simple CamelCase from underscore parts
                    # "getting_started" → "GettingStarted"
                    simple_camel = ''.join(word.capitalize() for word in parts)
                    variations.add(simple_camel)
                    
                    # Variation 2: With underscores kept
                    # "getting_started" → "Getting_Started"
                    underscored = '_'.join(word.capitalize() for word in parts)
                    variations.add(underscored)
                    
                    # Variation 3: Handle "redmineXXXX" pattern specially
                    # "redmineaccounts" → "RedmineAccounts"
                    for part in parts:
                        if part.startswith('redmine') and len(part) > 7:
                            # Split "redmine" from the rest
                            rest = part[7:]  # Everything after "redmine"
                            if rest:
                                # Create variation with split
                                new_parts = [p for p in parts if p != part]  # Remove original part
                                new_parts.extend(['redmine', rest])  # Add split parts
                                redmine_camel = ''.join(word.capitalize() for word in new_parts)
                                variations.add(redmine_camel)  # RedmineAccounts
                    
                    # Variation 4: All lowercase
                    variations.add(sanitized_name)
                    
                    # Variation 5: Original with underscores (for pages like Getting_Started)
                    variations.add(sanitized_name.replace('_', '_').title())
                    
                    # Add all variations to processed set
                    for var in variations:
                        self._processed_pages.add(var)
                    
                    self._logger.debug(f"Matched {pdf_path.name} → {len(variations)} variations: {variations}")
                    loaded_count += 1
            
            if loaded_count > 0:
                self._logger.info(f"📋 Found {loaded_count} existing PDFs - added {len(self._processed_pages)} page name variations to skip list")
        
        except Exception as e:
            self._logger.warning(f"Failed to scan for existing PDFs: {e}")


def get_wiki_output_dir():
    """Get output directory for wiki PDFs."""
    base_dir = os.getenv('WEBSCRAPPER_PDF_FOLDER', './Data/WebDoc')
    output_dir = os.path.join(base_dir, 'redmine_wiki')
    Path(output_dir).mkdir(parents=True, exist_ok=True)


    return output_dir
