"""
Redmine Wiki Documentation Scraper Configuration
NOW USING JSON API! https://www.redmine.org/projects/redmine/wiki/{page}.json
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

from .RedmineWikiHandler import RedmineWikiHandler, get_wiki_output_dir
from ..OutputHandlers.DocumentationPdfHandler import DocumentationPdfHandler  # NEW: Use doc handler


# Load environment variables
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(dotenv_path=env_path)


def setup_logging(log_level=logging.INFO):
    """Setup logging configuration."""
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] [%(name)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # Suppress noisy loggers
    logging.getLogger('PIL').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    
    return logging.getLogger(__name__)


def run_wiki_scraper(use_gemini: bool = True, request_delay: float = 2.0, use_checkpoint: bool = True):
    """Run the Redmine Wiki scraper."""
    output_dir = get_wiki_output_dir()
    
    print("🚀 Redmine Wiki Documentation Scraper (API-Based)")
    print(f"   Output directory: {output_dir}")
    print(f"   Gemini image descriptions: {'Enabled' if use_gemini else 'Disabled'}")
    print(f"   Checkpoint: {'Enabled' if use_checkpoint else 'Disabled'}")
    print(f"   Features: Textile parsing, attachments, language detection, PDF metadata")
    print(f"   Format: Clean documentation layout (no Q&A format)")  # NEW
    print()
    
    logger = setup_logging(log_level=logging.INFO)
    
    # NEW: Setup documentation-specific output handler
    output_handler = DocumentationPdfHandler(
        tmp_dir=output_dir,
        logger=logger
    )
    
    # Setup html2text engine
    try:
        import html2text
        html2text_engine = html2text.HTML2Text()
        html2text_engine.ignore_links = False  # Keep links in wiki docs
        html2text_engine.ignore_images = False
        html2text_engine.body_width = 0  # No wrapping
        output_handler.set_engine(html2text_engine)
    except ImportError:
        logger.warning("html2text not available")
    
    # Create and run handler
    handler = RedmineWikiHandler(
        logger=logger,
        output_handler=output_handler,
        use_gemini=use_gemini,
        request_delay=request_delay,
        use_checkpoint=use_checkpoint
    )
    
    try:
        handler.start()
    except KeyboardInterrupt:
        logger.info("⏸️  Interrupted by user")
    
    logger.info("✅ Wiki scraping complete!")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Redmine Wiki Documentation Scraper (API-Based)')
    parser.add_argument('--no-gemini', action='store_true',
                       help='Disable Gemini image descriptions')
    parser.add_argument('--delay', type=float, default=2.0,
                       help='Delay between requests in seconds (default: 2.0)')
    parser.add_argument('--no-checkpoint', action='store_true',
                       help='Disable checkpoint system')
    
    args = parser.parse_args()
    
    run_wiki_scraper(
        use_gemini=not args.no_gemini,
        request_delay=args.delay,
        use_checkpoint=not args.no_checkpoint
    )
