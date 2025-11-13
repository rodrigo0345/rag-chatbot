"""
Redmine API Handler
Uses Redmine's JSON API instead of web scraping - faster and no rate limits!
Includes ALL features from RedmineIssuesHandler: image processing, attachments, etc.
"""

import json
import time
import requests
import os
import re
from pathlib import Path
from datetime import datetime
from logging import Logger
from typing import Optional, Dict, List
from io import BytesIO
import string
from langdetect import detect, LangDetectException

# Gemini for images
import google.generativeai as genai
from PIL import Image

# PDF processing
try:
    import PyPDF2
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

from Code.WebscrapingService.src.OutputHandlers import OutputHandler
from Code.WebscrapingService.src.Types.FormatedIssue import FormattedIssue, IssueType


# NEW: Add exception class at top of file (BEFORE the classes)
class PDFHasImagesException(Exception):
    """Raised when a PDF contains images and needs Gemini processing."""
    pass


class QuotaExhaustedException(Exception):
    """Raised when Gemini API quota is exhausted."""
    pass


class GeminiImageDescriber:
    """Handles image description using Gemini Vision API."""
    
    # Copy ALL the class constants and methods from RedmineIssuesHandler.py
    SUPPORTED_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.heic', '.heif', '.gif', '.bmp'}
    
    SUPPORTED_TEXT_EXTENSIONS = {
        '.txt', '.log', '.md', '.markdown', '.csv', '.tsv',
        '.html', '.htm', '.css', '.scss', '.sass', '.less',
        '.json', '.xml', '.ini', '.conf', '.cfg', '.toml',
        '.py', '.js', '.ts', '.java', '.c', '.cpp', '.h', '.hpp',
        '.rb', '.go', '.rs', '.php', '.sh', '.bash', '.sql',
        '.diff', '.patch', '.rst', '.asciidoc', '.adoc',
    }
    
    TRANSLATION_FILE_PATTERNS = [
        r'\.yml$', r'\.yaml$',
        r'locales/', r'locale/', r'/i18n/', r'/translations/',
        r'^(en|es|fr|de|ja|zh|pt|ru|it|cs|bg|tr|sv)\.',
    ]
    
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
        
        # Initialize Gemini API
        api_key = os.getenv('GEMINI_KEY')
        if not api_key:
            self._logger.error("GEMINI_KEY not found in environment variables!")
            self._all_quotas_exhausted = True
            return
        
        try:
            genai.configure(api_key=api_key)
            self._logger.info("🔍 Gemini API initialized")
        except Exception as e:
            self._logger.error(f"Failed to initialize Gemini: {e}")
            self._all_quotas_exhausted = True
    
    @classmethod
    def is_supported_image(cls, filename: str) -> bool:
        """Check if file is a supported image type."""
        if not filename:
            return False
        parts = filename.lower().rsplit('.', 1)
        if len(parts) < 2:
            return False
        ext = '.' + parts[-1]
        return ext in cls.SUPPORTED_IMAGE_EXTENSIONS
    
    @classmethod
    def is_text_file(cls, filename: str) -> bool:
        """Check if file is a text file (excludes translations)."""
        if not filename or cls.is_translation_file(filename):
            return False
        parts = filename.lower().rsplit('.', 1)
        if len(parts) < 2:
            return False
        ext = '.' + parts[-1]
        return ext in cls.SUPPORTED_TEXT_EXTENSIONS
    
    @classmethod
    def is_translation_file(cls, filename: str) -> bool:
        """Check if file is a translation file."""
        if not filename:
            return False
        filename_lower = filename.lower()
        for pattern in cls.TRANSLATION_FILE_PATTERNS:
            if re.search(pattern, filename_lower):
                return True
        return False
    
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
            
            for idx, info in enumerate(image_infos, 1):
                response = requests.get(info['url'], timeout=30)
                response.raise_for_status()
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
            
            # Build prompt based on count
            is_single = len(image_infos) == 1
            prompt = self._build_prompt(image_contexts, is_single)
            
            # Prepare content list
            content = [prompt] + images
            
            # Call Gemini
            response = self._model.generate_content(content)
            
            if hasattr(response, 'prompt_feedback') and response.prompt_feedback.block_reason:
                raise QuotaExhaustedException("Images blocked by Gemini safety filters")
            
            raw_text = response.text.strip()
            
            # Parse the response
            descriptions = self._parse_descriptions(raw_text, len(image_infos), is_single)
            
            # Validate count
            if len(descriptions) != len(image_infos):
                self._logger.warning(
                    f"Mismatched descriptions: expected {len(image_infos)}, "
                    f"got {len(descriptions)}. Falling back to single calls."
                )
                # Fallback to individual descriptions
                descriptions = []
                for info in image_infos:
                    desc = self.describe_image(info['url'], info.get('context'))
                    descriptions.append(desc)
            
            return descriptions
            
        except Exception as e:
            error_msg = str(e)
            if '429' in error_msg or 'quota' in error_msg.lower() or 'Resource has been exhausted' in error_msg:
                self._logger.warning(f"⚠️ Quota exceeded for {self._current_model_name}")
                self._failed_models.add(self._current_model_name)
                self._model = None
                if self.select_model_for_image_count(len(image_infos)):
                    self._logger.info(f"🔄 Retrying batched image description with next model: {self._current_model_name}")
                    return self.describe_images(image_infos)  # Recursive retry
                else:
                    raise QuotaExhaustedException("All Gemini Vision model quotas exhausted")
            else:
                raise QuotaExhaustedException(f"Failed to describe images: {e}")
    
    def _build_prompt(self, image_contexts: List[Dict], is_single: bool) -> str:
        """Build the Gemini prompt for image description."""
        
        # Build context section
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
{'This image is' if is_single else 'These images are'} from a Redmine issue tracker (a bug/feature tracking system).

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
        """Parse image descriptions from Gemini response. Fail if output is missing/malformed."""
        descriptions = []

        if is_single:
            # For single image, expect [Image: ... ]
            match = re.search(r'\[Image:(.*?)\]', raw_text, re.DOTALL)
            if match:
                descriptions.append(f"[Image:{match.group(1).strip()}]")
            else:
                # Try without number format
                match = re.search(r'\[Image\d*:(.*?)\]', raw_text, re.DOTALL)
                if match:
                    descriptions.append(f"[Image:{match.group(1).strip()}]")
        else:
            # For multiple images, split on [ImageN:
            blocks = re.split(r'\[Image\d+:', raw_text)
            for block in blocks[1:]:  # Skip first empty split
                end_idx = block.find(']')
                if end_idx != -1:
                    content = block[:end_idx].strip()
                    descriptions.append(f"[Image:{content}]")

        # If the output is empty or fewer than expected, pad with a clear error marker
        if len(descriptions) < expected_count:
            self._logger.warning(
                f"Gemini returned {len(descriptions)} image descriptions, expected {expected_count}. "
                f"Raising QuotaExhaustedException instead of padding."
            )
            raise QuotaExhaustedException("Gemini output missing or malformed")

        return descriptions
    
    def describe_image(self, file_url: str, context: dict = None) -> str:
        """Describe a single image using Gemini (fallback or for single use)."""
        context = context or {}
        filename = context.get('alt', 'unknown')
        return self.describe_images([{
            'url': file_url,
            'filename': filename,
            'context': context
        }])[0]


class RedmineApiHandler:
    """Handles Redmine issue fetching via JSON API (no Selenium!)."""
    
    API_BASE = "https://www.redmine.org"
    ISSUES_PER_PAGE = 25
    
    # Translation keywords (from RedmineIssuesHandler)
    TRANSLATION_ISSUE_KEYWORDS = [
        'translation', 'translate', 'i18n', 'l10n', 'language',
        'chinese', 'japanese', 'french', 'german', 'spanish', 'russian',
        'italian', 'czech', 'bulgarian', 'turkish', 'swedish', 'portuguese',
        'zh-cn', 'zh-tw', 'ja-jp', 'fr-fr', 'de-de', 'es-es', 'ru-ru',
        'it-it', 'cs-cz', 'bg-bg', 'tr-tr', 'sv-se', 'pt-br', 'pt-pt',
    ]
    
    def __init__(
        self,
        logger: Logger,
        output_handler: OutputHandler,
        checkpoint_file: str = "redmine_api_checkpoint.json",
        use_checkpoint: bool = True,
        skip_images_for_now: bool = False,
        request_delay: float = 2.0
    ):
        self._logger = logger
        self._output_handler = output_handler
        self._checkpoint_file = checkpoint_file
        self._use_checkpoint = use_checkpoint
        self._skip_images_for_now = skip_images_for_now
        self._request_delay = request_delay
        
        self._processed_issues = set()
        self._current_offset = 0
        self._total_count = 0
        self._pdfs_generated_count = 0
        
        # NEW: Rotate User-Agent periodically (like RedmineIssuesHandler)
        import random
        USER_AGENTS = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
        ]
        
        # HTTP session with rotating User-Agent
        self._session = requests.Session()
        self._session.headers.update({
            'Accept': 'application/json',
            'User-Agent': random.choice(USER_AGENTS),
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        self._user_agents = USER_AGENTS
        self._last_ua_rotation = 0
        
        # Initialize Gemini
        self._image_describer = GeminiImageDescriber(logger)
        
        # Load checkpoint & existing PDFs
        if use_checkpoint:
            self._load_checkpoint()
        self._load_existing_pdfs()
    
    def start(self):
        """Main entry point - process all issues."""
        self._logger.info("🚀 Starting Redmine API scraper")
        
        # Get total count first
        self._get_total_count()
        self._logger.info(f"📊 Found {self._total_count} total issues")
        
        while self._current_offset < self._total_count:
            try:
                self._process_page()
                self._current_offset += self.ISSUES_PER_PAGE
                self._save_checkpoint()
                
                # Rate limiting
                if self._request_delay > 0:
                    time.sleep(self._request_delay)
            
            except KeyboardInterrupt:
                self._logger.info("⏸️  Interrupted by user")
                self._save_checkpoint()
                break
            except Exception as e:
                self._logger.error(f"Error processing page at offset {self._current_offset}: {e}")
                continue
        
        self._logger.info(f"✅ Finished! Processed {len(self._processed_issues)} issues total")
    
    def _get_total_count(self):
        """Get total number of closed issues."""
        url = f"{self.API_BASE}/issues.json"
        params = {
            'status_id': 'closed',
            'sort': 'id:desc',
            'limit': 1,
            'offset': 0
        }
        
        response = self._session.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        self._total_count = data.get('total_count', 0)
    
    def _rotate_user_agent(self):
        """Rotate User-Agent every 50 requests to avoid pattern detection."""
        import random
        if self._pdfs_generated_count > 0 and self._pdfs_generated_count % 50 == 0:
            if self._pdfs_generated_count != self._last_ua_rotation:
                new_ua = random.choice(self._user_agents)
                self._session.headers['User-Agent'] = new_ua
                self._logger.debug(f"🔄 Rotated User-Agent")
                self._last_ua_rotation = self._pdfs_generated_count
    
    def _process_page(self):
        """Fetch and process one page of issues."""
        url = f"{self.API_BASE}/issues.json"
        params = {
            'status_id': 'closed',
            'sort': 'id:desc',
            'limit': self.ISSUES_PER_PAGE,
            'offset': self._current_offset,
            'include': 'journals,attachments,relations'  # <-- THIS MUST BE PRESENT
        }
        
        page_num = (self._current_offset // self.ISSUES_PER_PAGE) + 1
        self._logger.info(f"📄 Page {page_num}: Fetching issues {self._current_offset}-{self._current_offset + self.ISSUES_PER_PAGE}")
        
        # NEW: Rotate User-Agent periodically
        self._rotate_user_agent()
        
        response = self._session.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        issues = data.get('issues', [])
        
        # Track stats for this page
        processed_this_page = 0
        skipped_this_page = 0
        
        for issue_data in issues:
            issue_id = str(issue_data['id'])

            if issue_id in self._processed_issues:
                self._logger.debug(f"Skipping already processed issue #{issue_id}")
                skipped_this_page += 1
                continue

            # NEW: Fetch full issue details with journals for each issue
            try:
                detail_url = f"{self.API_BASE}/issues/{issue_id}.json"
                detail_params = {'include': 'journals,attachments,relations'}
                
                # Retry mechanism for transient errors
                for attempt in range(3):
                    try:
                        detail_resp = self._session.get(detail_url, params=detail_params, timeout=30)
                        # --- Robust error code checks ---
                        if detail_resp.status_code in [404, 429, 503, 504, 502, 500]:
                            self._logger.warning(
                                f"🚫 HTTP error {detail_resp.status_code} for issue #{issue_id} - skipping (attempt {attempt+1}/3)"
                            )
                            if attempt < 2:
                                time.sleep(10)
                                continue
                            skipped_this_page += 1
                            break
                        # --- Suspiciously small or HTML error ---
                        if detail_resp.headers.get("Content-Type", "").startswith("text/html") or len(detail_resp.content) < 200:
                            self._logger.warning(f"🚫 Possible rate limit or error page for issue #{issue_id} - skipping")
                            skipped_this_page += 1
                            break
                        try:
                            detail_json = detail_resp.json()
                        except Exception as e:
                            self._logger.warning(f"🚫 Invalid JSON for issue #{issue_id}: {e}")
                            skipped_this_page += 1
                            break
                        if "issue" not in detail_json:
                            self._logger.warning(f"🚫 No 'issue' key in JSON for issue #{issue_id} - skipping")
                            skipped_this_page += 1
                            break
                        full_issue_data = detail_json.get('issue', {})
                        self._process_issue(full_issue_data)
                        processed_this_page += 1
                        break  # Success, break out of retry loop
                    except Exception as e:
                        if attempt < 2:
                            self._logger.warning(f"Retrying issue #{issue_id} (attempt {attempt+2}/3) due to error: {e}")
                            time.sleep(5)
                        else:
                            self._logger.warning(f"Failed to fetch details for issue #{issue_id} after 3 attempts: {e}")
                            skipped_this_page += 1
                            break
            except Exception as e:
                self._logger.warning(f"Failed to fetch details for issue #{issue_id}: {e}")
                skipped_this_page += 1
                continue

        self._logger.info(f"✅ Page {page_num}: Processed {processed_this_page}, Skipped {skipped_this_page}")
    
    def _count_images(self, data: Dict) -> int:
        """Count images in issue (description + attachments)."""
        count = 0
        
        # Check description for inline images (API doesn't include HTML, so this is approximate)
        description = data.get('description', '')
        # Look for image references in markdown/textile
        count += len(re.findall(r'!\[.*?\]\(.*?\)|!.*?\.(png|jpg|jpeg|gif)', description, re.IGNORECASE))
        
        # Check attachments - CRITICAL: Count PDFs as needing API too!
        for attachment in data.get('attachments', []):
            filename = attachment.get('filename', '').lower()
            if GeminiImageDescriber.is_supported_image(filename):
                count += 1
            elif filename.endswith('.pdf'):
                # PDFs need inspection - assume they have images unless proven otherwise
                count += 1
        
        return count
    
    def _process_pdf_attachment(self, url: str, filename: str, size: str, author: str, date: str) -> str:
        """
        Process PDF attachment (FULL LOGIC FROM RedmineIssuesHandler).
        
        Steps:
        1. Download PDF
        2. Check if it has images using PyPDF2
        3. If HAS images → Skip and DON'T mark issue as processed (need Gemini tomorrow)
        4. If NO images → Extract text and include it
        """
        if not PDF_SUPPORT:
            return f"- {filename} ({size}, by {author} on {date}) [PDF - PyPDF2 not installed]"
        
        try:
            self._logger.debug(f"Downloading PDF: {filename}")
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            pdf_file = BytesIO(response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            # CRITICAL: Check if PDF contains images
            has_images = self._pdf_has_images(pdf_reader)
            
            if has_images:
                # PDF has images - issue should be SKIPPED in text-first mode
                self._logger.debug(f"PDF {filename} contains images - marking for skip")
                # RAISE EXCEPTION to skip this issue (don't mark as processed)
                raise PDFHasImagesException(f"PDF {filename} contains images")
            
            # NO IMAGES: Extract text from all pages
            text_parts = []
            for page_num, page in enumerate(pdf_reader.pages, 1):
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        text_parts.append(f"Page {page_num}:\n{text.strip()}")
                except Exception as e:
                    self._logger.warning(f"Failed to extract text from page {page_num} of {filename}: {e}")
            
            if text_parts:
                full_text = "\n\n".join(text_parts)
                
                # Truncate if too long
                if len(full_text) > 5000:
                    return f"- {filename} ({size}, by {author} on {date}):\n  [PDF Content (truncated):\n  {full_text[:5000]}...]"
                else:
                    return f"- {filename} ({size}, by {author} on {date}):\n  [PDF Content:\n  {full_text}]"
            else:
                return f"- {filename} ({size}, by {author} on {date}) [PDF - no extractable text]"
        
        except PDFHasImagesException:
            # Re-raise to caller so issue gets skipped
            raise
        except Exception as e:
            self._logger.warning(f"Failed to process PDF {filename}: {e}")
            return f"- {filename} ({size}, by {author} on {date}) [PDF - processing failed]"
    
    def _pdf_has_images(self, pdf_reader: PyPDF2.PdfReader) -> bool:
        """
        Check if a PDF contains embedded images.
        Same logic as RedmineIssuesHandler.
        
        Returns:
            True if PDF contains images, False otherwise
        """
        try:
            for page in pdf_reader.pages:
                # Check if page has /XObject resources (images)
                if '/Resources' in page:
                    resources = page['/Resources']
                    if '/XObject' in resources:
                        xobjects = resources['/XObject']
                        if xobjects:
                            # Check if any XObject is an image
                            for obj in xobjects.values():
                                if hasattr(obj, 'get_object'):
                                    obj = obj.get_object()
                                if '/Subtype' in obj and obj['/Subtype'] == '/Image':
                                    self._logger.debug(f"PDF contains embedded image")
                                    return True
            return False
        except Exception as e:
            self._logger.warning(f"Error checking for images in PDF: {e}")
            # CRITICAL: Assume it has images if we can't check (safer for text-first mode)
            return True
    
    def _process_attachments(self, data: Dict) -> str:
        """Process file attachments (FULL FEATURE PARITY with exception handling!)."""
        attachments = data.get('attachments', [])
        if not attachments:
            return ""
        
        parts = [f"Attachments ({len(attachments)} files):"]
        
        # Collect image attachments for batching
        image_infos = []
        image_metas = []  # To store size, author, date, etc.
        
        for att in attachments:
            filename = att.get('filename', 'unknown')
            file_size = f"{att.get('filesize', 0) / 1024:.1f} KB"
            author = att.get('author', {}).get('name', 'Unknown')
            created = att.get('created_on', 'Unknown')[:10]
            content_url = att.get('content_url', '')
            
            # Make absolute URL
            if content_url and not content_url.startswith('http'):
                content_url = f"{self.API_BASE}{content_url}"
            
            # Process based on type
            if GeminiImageDescriber.is_supported_image(filename):
                # Collect for batch
                image_infos.append({
                    'url': content_url,
                    'filename': filename,
                    'context': {'alt': filename}
                })
                image_metas.append({
                    'filename': filename,
                    'size': file_size,
                    'author': author,
                    'date': created
                })
            
            elif filename.lower().endswith('.pdf'):
                # PDF: Extract text OR skip if has images
                try:
                    parts.append(self._process_pdf_attachment(content_url, filename, file_size, author, created))
                except PDFHasImagesException:
                    # PDF has images - re-raise to skip entire issue
                    self._logger.info(f"PDF {filename} has images - will skip issue in text-first mode")
                    raise
            
            elif GeminiImageDescriber.is_translation_file(filename):
                # TRANSLATION: Skip
                self._logger.debug(f"Skipping translation file: {filename}")
                continue
            
            elif GeminiImageDescriber.is_text_file(filename):
                # TEXT: Download and include
                parts.append(self._process_text_attachment(content_url, filename, file_size, author, created))
            
            else:
                # OTHER: Just list
                parts.append(f"- {filename} ({file_size}, by {author} on {created})")
        
        # Process batched images if any
        if image_infos:
            try:
                descriptions = self._image_describer.describe_images(image_infos)
                for desc, meta in zip(descriptions, image_metas):
                    parts.append(f"- {meta['filename']} ({meta['size']}, by {meta['author']} on {meta['date']}):\n  {desc}")
            except QuotaExhaustedException:
                raise
        
        return "\n".join(parts) if len(parts) > 1 else ""
    
    def _process_issue(self, issue_data: Dict):
        """Process a single issue from API data (NOW WITH FULL FEATURE SET!)."""
        issue_id = str(issue_data['id'])
        
        # DEBUG: Print journal notes for this issue 
        if issue_id == "42509":
            self._logger.debug(f"Journals for issue #{issue_id}:")
            for idx, j in enumerate(issue_data.get('journals', [])):
                notes = j.get('notes')
                self._logger.debug(f"  Journal {idx}: notes={repr(notes)} | notes.strip()={repr(notes.strip()) if isinstance(notes, str) else 'N/A'}")
        
        # Filter: Translation issues
        if self._is_translation_issue(issue_data):
            self._logger.info(f"📝 Skipping issue #{issue_id} - translation-related")
            self._processed_issues.add(issue_id)
            return

        # NEW: Only process issues where subject or description contains Roman letters
        subject = issue_data.get('subject', '')
        description = issue_data.get('description', '')
        if not (self._contains_roman_letters(subject) or self._contains_roman_letters(description)):
            self._logger.info(f"📝 Skipping issue #{issue_id} - non-English (subject and description lack Roman letters)")
            return

        # Only process issues where subject or description is detected as English
        if not (self._is_english(subject) or self._is_english(description)):
            self._logger.info(f"📝 Skipping issue #{issue_id} - not detected as English (subject/description)")
            return

        # Filter: No comments - FIXED: Check for non-empty notes properly!
        journals_with_notes = [
            j for j in issue_data.get('journals', [])
            if isinstance(j.get('notes'), str) and j.get('notes').strip()
        ]
        if not journals_with_notes:
            self._logger.info(f"📝 Skipping issue #{issue_id} - no comments")
            self._processed_issues.add(issue_id)
            return
        
        # Count images (NEW!)
        image_count = self._count_images(issue_data)
        
        # Filter: Images in text-first mode
        if self._skip_images_for_now and image_count > 0:
            self._logger.info(f"📝 Skipping issue #{issue_id} - has {image_count} images (text-first mode)")
            return  # Don't mark as processed - process later with images
        
        # Select Gemini model if needed (NEW!)
        if image_count > 0:
            if not self._image_describer.select_model_for_image_count(image_count):
                self._logger.warning(f"⏭️ Skipping issue #{issue_id} - no Gemini model available")
                return
            self._logger.info(f"📸 Processing issue #{issue_id} with {image_count} images")
        
        # Format issue (NOW WITH IMAGES AND PDF HANDLING!)
        try:
            formatted_issue = self._format_issue(issue_data)
        except QuotaExhaustedException:
            self._logger.warning(f"⚠️ All Gemini quotas exhausted during issue #{issue_id}")
            if not self._skip_images_for_now:
                self._skip_images_for_now = True
                self._logger.warning("🔄 AUTO-SWITCHED TO TEXT-ONLY MODE")
            return  # Don't mark as processed
        except PDFHasImagesException as e:
            # PDF has images - skip in text-first mode
            self._logger.info(f"📝 Skipping issue #{issue_id} - PDF with images: {e}")
            return  # Don't mark as processed - retry tomorrow with Gemini
        
        if not formatted_issue:
            return

        # --- STRICTER: Prevent blank PDFs (API-specific) ---
        # Only generate PDF if there is a real description or at least one real comment
        desc = (issue_data.get('description') or '').strip()
        has_real_description = bool(desc and desc.lower() != "no description")
        has_real_comment = any(
            isinstance(j.get('notes'), str) and j.get('notes').strip()
            for j in issue_data.get('journals', [])
        )
        if not has_real_description and not has_real_comment:
            self._logger.warning(
                f"🚫 Skipping PDF for issue #{issue_data.get('id')} due to missing description and comments (API returned empty content)"
            )
            return
        # --- END STRICTER CHECK ---

        # Skip very small/low-value issues for RAG (tunable)
        min_content_length = 30
        question = getattr(formatted_issue, "question", "")
        answer = getattr(formatted_issue, "answer", "")
        if (not question or len(question.strip()) < min_content_length) and \
           (not answer or len(answer.strip()) < min_content_length):
            self._logger.warning(
                f"🚫 Skipping PDF for issue #{issue_data.get('id')} due to empty or trivial content"
            )
            return

        MIN_CHARS = 20
        MIN_WORDS = 3
        q = (formatted_issue.question or "").strip()
        a = (formatted_issue.answer or "").strip()
        if (len(q) < MIN_CHARS and len(a) < MIN_CHARS) and \
           (len(q.split()) < MIN_WORDS and len(a.split()) < MIN_WORDS):
            self._logger.warning(f"🚫 Skipping PDF for issue #{issue_id} due to empty/too-short content")
            return
        
        # Generate PDF
        prefix = f"issue_redmine_{issue_id}_"
        self._output_handler.generate_report([formatted_issue], prefix)
        self._logger.info(f"✅ Generated PDF for issue #{issue_id}")
        
        # Rate limiting pauses (NEW!)
        self._pdfs_generated_count += 1
        
        if self._pdfs_generated_count % 25 == 0:
            self._logger.info(f"⏸️  Generated {self._pdfs_generated_count} PDFs - pausing 60s...")
            time.sleep(60)
        elif self._pdfs_generated_count % 100 == 0:
            self._logger.info(f"⏸️  Generated {self._pdfs_generated_count} PDFs - pausing 120s...")
            time.sleep(120)
        
        self._processed_issues.add(issue_id)
    
    def _load_checkpoint(self):
        """Load checkpoint from file."""
        path = Path(self._checkpoint_file)
        if not path.exists():
            self._logger.info("📂 No checkpoint found - starting fresh")
            return
        
        try:
            with open(path, 'r') as f:
                data = json.load(f)
                self._processed_issues = set(data.get('processed_issues', []))
                self._current_offset = data.get('current_offset', 0)
                self._logger.info(
                    f"📂 Loaded checkpoint: {len(self._processed_issues)} issues processed, "
                    f"offset {self._current_offset}"
                )
        except Exception as e:
            self._logger.warning(f"Failed to load checkpoint: {e}")
    
    def _save_checkpoint(self):
        """Save checkpoint to file."""
        if not self._use_checkpoint:
            return
        
        try:
            data = {
                'processed_issues': sorted(list(self._processed_issues), key=int, reverse=True),  # Sort for readability
                'current_offset': self._current_offset,
                'timestamp': datetime.now().isoformat(),
                'total_processed': len(self._processed_issues)
            }
            with open(self._checkpoint_file, 'w') as f:
                json.dump(data, f, indent=2)
            self._logger.debug(f"💾 Checkpoint saved: {len(self._processed_issues)} issues, offset {self._current_offset}")
        except Exception as e:
            self._logger.warning(f"Failed to save checkpoint: {e}")
    
    def _load_existing_pdfs(self):
        """Scan for existing PDFs and add to processed set - ONLY skip truly empty PDFs (<1KB)."""
        try:
            from .redmine_config import get_pdf_output_dir
            output_folder = Path(get_pdf_output_dir())
            
            if not output_folder.exists():
                return
            
            pdf_pattern = "issue_redmine_*_*.pdf"
            existing_pdfs = list(output_folder.glob(pdf_pattern))
            
            loaded_count = 0
            skipped_small_pdfs = 0
            
            for pdf_path in existing_pdfs:
                # Only skip PDFs smaller than 1KB (very likely corrupt/empty)
                size_kb = pdf_path.stat().st_size / 1024
                if size_kb < 0.5:
                    skipped_small_pdfs += 1
                    continue  # Don't add to processed_issues - reprocess these!
                
                # Extract issue ID: issue_redmine_43388_20250115.pdf
                import re
                match = re.search(r'issue_redmine_(\d+)_', pdf_path.name)
                if match:
                    issue_id = match.group(1)
                    self._processed_issues.add(issue_id)
                    loaded_count += 1
            
            if loaded_count > 0:
                self._logger.info(f"📋 Found {loaded_count} existing good PDFs - will skip those issues")
            if skipped_small_pdfs > 0:
                self._logger.info(f"⚠️  Found {skipped_small_pdfs} tiny PDFs (<1KB) - will reprocess those issues")
        
        except Exception as e:
            self._logger.warning(f"Failed to scan for existing PDFs: {e}")
    
    def _format_issue(self, data: Dict) -> Optional[FormattedIssue]:
        """Convert API data to FormattedIssue (WITH ALL METADATA!)."""
        try:
            issue_id = data['id']
            title = data.get('subject', 'No title')

            # --- Escape &, <, > and ALL HTML tags in title to avoid XML/HTML errors ---
            def escape_xml(text):
                if not isinstance(text, str):
                    return text
                # Remove all HTML tags
                text = re.sub(r'<[^>]+>', '', text)
                # Escape &, <, >
                return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            title = escape_xml(title)
            
            # Build question (metadata + description) - MORE COMPLETE!
            metadata_parts = [
                f"Tracker: {data.get('tracker', {}).get('name', 'Unknown')}",
                f"Status: {data.get('status', {}).get('name', 'Unknown')}",
                f"Priority: {data.get('priority', {}).get('name', 'Unknown')}",
                f"Author: {data.get('author', {}).get('name', 'Unknown')}",
                f"Created: {data.get('created_on', 'Unknown')[:10]}",
                f"Updated: {data.get('updated_on', 'Unknown')[:10]}"
            ]
            
            # Add assignee if present
            if data.get('assigned_to'):
                metadata_parts.append(f"Assigned to: {data['assigned_to'].get('name', 'Unknown')}")
            
            # Add category if present
            if data.get('category'):
                metadata_parts.append(f"Category: {data['category'].get('name', 'Unknown')}")
            
            # Add version if present
            if data.get('fixed_version'):
                metadata_parts.append(f"Target version: {data['fixed_version'].get('name', 'Unknown')}")
            
            metadata = "\n".join(metadata_parts)
            
            description = data.get('description', 'No description')
            description = escape_xml(description)
            
            # NEW: Process attachments (images, PDFs, text files)!
            try:
                attachments_text = self._process_attachments(data)
                if attachments_text:
                    description += f"\n\n{attachments_text}"
            except PDFHasImagesException:
                raise
            
            # Add related issues if present
            if data.get('relations'):
                related_parts = ["Related Issues:"]
                for relation in data['relations']:
                    rel_id = relation.get('issue_id') or relation.get('issue_to_id')
                    rel_type = relation.get('relation_type', 'related')
                    related_parts.append(f"- {rel_type} #{rel_id}")
                description += "\n\n" + "\n".join(related_parts)
            
            question = f"Issue #{issue_id}: {title}\n\n{metadata}\n\nDescription:\n{description}"
            
            # Build answer (comments) - FIXED: Only include journals with actual text!
            comments = []
            for idx, journal in enumerate(data.get('journals', []), 1):
                notes = journal.get('notes')
                if isinstance(notes, str):
                    notes_stripped = notes.strip()
                else:
                    notes_stripped = ""
                if notes_stripped:
                    user = journal.get('user', {}).get('name', 'Unknown')
                    date = journal.get('created_on', 'Unknown')[:10]
                    # --- Escape &, <, > in comments as well ---
                    notes_stripped = escape_xml(notes_stripped)
                    comments.append(f"Comment #{idx} by {user} on {date}:\n{notes_stripped}")
            
            answer = "\n\n".join(comments) if comments else "No comments"
            
            return FormattedIssue(
                title=f"Redmine Issue #{issue_id}: {title}",
                url=f"{self.API_BASE}/issues/{issue_id}",
                question=question,
                answer=answer,
                date=datetime.now().strftime("%Y-%m-%d"),
                type=IssueType.REDMINE_ISSUE
            )
        
        except PDFHasImagesException:
            raise
        except Exception as e:
            self._logger.error(f"Failed to format issue: {e}", exc_info=True)
            return None
    
    def _process_text_attachment(self, url: str, filename: str, size: str, author: str, date: str) -> str:
        """Process text file attachment (WITH ENCODING DETECTION!)."""
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            # Try multiple encodings (same as RedmineIssuesHandler)
            for encoding in ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    content = response.content.decode(encoding).strip()
                    self._logger.debug(f"Successfully decoded {filename} with {encoding}")
                    
                    if len(content) > 5000:
                        return f"- {filename} ({size}, by {author} on {date}):\n  [Text File (truncated):\n  {content[:5000]}...]"
                    else:
                        return f"- {filename} ({size}, by {author} on {date}):\n  [Text File:\n  {content}]"
                except UnicodeDecodeError:
                    continue
            
            return f"- {filename} ({size}, by {author} on {date}) [Text file - decode failed]"
        
        except Exception as e:
            self._logger.warning(f"Failed to download {filename}: {e}")
            return f"- {filename} ({size}, by {author} on {date}) [Text file - download failed]"
    
    def _process_image_attachment(self, url: str, filename: str, size: str, author: str, date: str) -> str:
        """Process image attachment with Gemini."""
        try:
            description = self._image_describer.describe_image(url, {'alt': filename})
            return f"- {filename} ({size}, by {author} on {date}):\n  {description}"
        except QuotaExhaustedException:
            raise
        except Exception as e:
            self._logger.warning(f"Failed to process image {filename}: {e}")
            return f"- {filename} ({size}, by {author} on {date}) [Image - processing failed]"
    
    def _is_translation_issue(self, data: Dict) -> bool:
        """Check if issue is translation-related (IMPROVED LOGIC!)."""
        # Check subject
        subject = data.get('subject', '').lower()
        if any(k in subject for k in self.TRANSLATION_ISSUE_KEYWORDS):
            return True
        
        # Check description (first 500 chars)
        description = data.get('description', '').lower()
        if any(k in description[:500] for k in self.TRANSLATION_ISSUE_KEYWORDS):
            return True
        
        # NEW: Also check category
        category = data.get('category', {}).get('name', '').lower()
        if 'translation' in category or 'i18n' in category or 'l10n' in category:
            return True
        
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