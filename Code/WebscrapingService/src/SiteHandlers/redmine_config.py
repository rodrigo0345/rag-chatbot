"""
Redmine Scraper Configuration & Usage Examples
"""

import os
import logging
from pathlib import Path
from datetime import datetime  # Keep only this one
from dotenv import load_dotenv
from .RedmineIssuesHandler import RedmineIssuesHandler
from ..OutputHandlers.PdfOutputHandler import PdfOutputHandler
import json
import re

# Load environment variables from .env file
env_path = Path(__file__).parent.parent.parent / '.env'
load_dotenv(dotenv_path=env_path)


def setup_logging(log_level=logging.INFO, log_file=None):
    """Setup logging configuration with cleaner, more readable format."""
    
    # Custom formatter for cleaner logs
    class CleanFormatter(logging.Formatter):
        """Custom formatter with color-coded prefixes and cleaner module names."""
        
        # Component name mappings for cleaner output
        COMPONENT_MAP = {
            'Code.WebscrapingService.src.SiteHandlers.RedmineIssuesHandler': 'Redmine',
            'Code.WebscrapingService.src.SiteHandlers.redmine_config': 'Config',
            'Code.WebscrapingService.src.OutputHandlers.PdfOutputHandler': 'PDF',
            'Code.WebscrapingService.src.SiteHandlers.SiteHandler': 'Scraper',
            '__main__': 'Main',
        }
        
        # Emoji prefixes for different log levels
        LEVEL_PREFIX = {
            'DEBUG':    '[DEBUG]',
            'INFO':     '[INFO ]',
            'WARNING':  '[  !  ]',
            'ERROR':    '[  X  ]',
            'CRITICAL': '[ !X! ]',
        }
        
        def format(self, record):
            # Get component name
            component = self.COMPONENT_MAP.get(record.name, record.name.split('.')[-1])
            
            # Add special handling for GeminiImageDescriber
            if 'GeminiImageDescriber' in record.pathname or 'gemini' in record.funcName.lower():
                component = 'Gemini'
            elif 'pdf' in record.funcName.lower() or 'PDF' in record.name:
                component = 'PDF'
            elif 'scraper' in record.funcName.lower() or 'Scraper' in record.threadName:
                component = 'Scraper'
            
            # Get level prefix
            level_prefix = self.LEVEL_PREFIX.get(record.levelname, '  ')
            
            # Format timestamp as HH:MM:SS
            timestamp = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
            
            # Build clean message
            return f"{timestamp} {level_prefix} [{component:8}] {record.getMessage()}"
    
    handlers = [logging.StreamHandler()]
    
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(CleanFormatter())
        handlers.append(file_handler)
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        handlers=handlers
    )
    
    # Apply clean formatter to console
    for handler in logging.root.handlers:
        if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
            handler.setFormatter(CleanFormatter())
    
    # Suppress noisy PIL debug messages
    logging.getLogger('PIL').setLevel(logging.WARNING)
    logging.getLogger('selenium').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    
    return logging.getLogger(__name__)


def get_pdf_output_dir(config_name: str = 'redmine'):
    """Get the PDF output directory from environment or use default."""
    base_dir = os.getenv('WEBSCRAPPER_PDF_FOLDER', './Data/WebDoc')
    # FIXED: All configs go to same 'redmine' directory (no subdirectories per config)
    output_dir = os.path.join(base_dir, 'redmine')
    # Ensure directory exists
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    return output_dir


def cleanup_pdfs_before_issue(checkpoint_file: str, issue_number: str):
    """
    Clean up PDFs and checkpoint for issues BEFORE (lower than) a given number.
    
    Since scraping goes newest→oldest (descending), this cleans up issues
    that came AFTER the given issue in the scrape order.
    
    Example: --cleanup-before=42737 removes all issues < 42737
    """
    logger = setup_logging()
    
    try:
        issue_num = int(issue_number)
    except ValueError:
        logger.error(f"Invalid issue number: {issue_number}")
        return
    
    # Load checkpoint
    checkpoint_path = Path(checkpoint_file)
    if not checkpoint_path.exists():
        logger.error(f"Checkpoint file not found: {checkpoint_file}")
        return
    
    with open(checkpoint_path, 'r') as f:
        checkpoint_data = json.load(f)
    
    processed_issues = set(checkpoint_data.get('processed_issues', []))
    
    # Find issues to remove (all issues BELOW the cutoff)
    issues_to_remove = {issue_id for issue_id in processed_issues if int(issue_id) < issue_num}
    
    if not issues_to_remove:
        logger.info(f"No issues found before #{issue_num}")
        return
    
    logger.info(f"Found {len(issues_to_remove)} issues before #{issue_num}")
    logger.info(f"Issue range to remove: #{min(map(int, issues_to_remove))} - #{max(map(int, issues_to_remove))}")
    
    # Confirm deletion
    print(f"\n⚠️  This will delete {len(issues_to_remove)} PDFs and remove them from checkpoint.")
    print(f"Continue? [y/N]: ", end='')
    confirm = input().strip().lower()
    
    if confirm != 'y':
        logger.info("❌ Cancelled")
        return
    
    # Remove PDFs
    pdf_dir = Path(get_pdf_output_dir())
    removed_count = 0
    
    for issue_id in issues_to_remove:
        # Pattern: issue_redmine_XXXXX_*.pdf
        pattern = f"issue_redmine_{issue_id}_*.pdf"
        for pdf_file in pdf_dir.glob(pattern):
            logger.info(f"Removing: {pdf_file.name}")
            pdf_file.unlink()
            removed_count += 1
    
    # Update checkpoint
    checkpoint_data['processed_issues'] = list(processed_issues - issues_to_remove)
    with open(checkpoint_path, 'w') as f:
        json.dump(checkpoint_data, f, indent=2)
    
    logger.info(f"✅ Removed {removed_count} PDFs and updated checkpoint")

def cleanup_empty_pdfs(checkpoint_file: str, min_size_kb: int = 1):
    """
    Find and clean up empty/corrupt PDFs (smaller than min_size_kb).
    Also removes them from the checkpoint.
    """
    logger = setup_logging()
    
    pdf_dir = Path(get_pdf_output_dir())
    if not pdf_dir.exists():
        logger.error(f"PDF directory not found: {pdf_dir}")
        return
    
    # Find small PDFs
    pattern = "issue_redmine_*.pdf"
    small_pdfs = []
    
    for pdf_file in pdf_dir.glob(pattern):
        size_kb = pdf_file.stat().st_size / 1024
        if size_kb < min_size_kb:
            small_pdfs.append((pdf_file, size_kb))
    
    if not small_pdfs:
        logger.info(f"✅ No empty PDFs found (checked for files < {min_size_kb}KB)")
        return
    
    logger.info(f"Found {len(small_pdfs)} potentially empty PDFs:")
    for pdf_file, size_kb in small_pdfs[:10]:  # Show first 10
        logger.info(f"  - {pdf_file.name} ({size_kb:.1f} KB)")
    
    if len(small_pdfs) > 10:
        logger.info(f"  ... and {len(small_pdfs) - 10} more")
    
    # Extract issue IDs
    issue_ids = set()
    for pdf_file, _ in small_pdfs:
        match = re.search(r'issue_redmine_(\d+)_', pdf_file.name)
        if match:
            issue_ids.add(match.group(1))
    
    # Sort issue IDs numerically for better display
    sorted_ids = sorted(issue_ids, key=int, reverse=True)
    logger.info(f"\nAffected issue range: #{sorted_ids[-1]} - #{sorted_ids[0]} ({len(issue_ids)} issues)")
    
    # Confirm deletion
    print(f"\nDelete these {len(small_pdfs)} PDFs and remove from checkpoint? [y/N]: ", end='')
    confirm = input().strip().lower()
    
    if confirm != 'y':
        logger.info("❌ Cancelled")
        return
    
    # Delete PDFs
    removed_count = 0
    for pdf_file, _ in small_pdfs:
        pdf_file.unlink()
        removed_count += 1
    
    logger.info(f"Deleted {removed_count} PDFs")
    
    # Update checkpoint
    checkpoint_path = Path(checkpoint_file)
    if checkpoint_path.exists():
        with open(checkpoint_path, 'r') as f:
            checkpoint_data = json.load(f)
        
        processed_issues = set(checkpoint_data.get('processed_issues', []))
        original_count = len(processed_issues)
        processed_issues -= issue_ids
        
        checkpoint_data['processed_issues'] = list(processed_issues)
        
        with open(checkpoint_path, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)
        
        logger.info(f"✅ Removed {original_count - len(processed_issues)} issues from checkpoint")
    
    logger.info(f"✅ Cleanup complete!")

# Configuration presets
CONFIGURATIONS = {
    'test': {
        'description': 'Quick test (50 issues)',
        'max_issues': 50,
        'checkpoint': 'checkpoint_test.json'
    },
    'recent': {
        'description': 'Recent issues (500 issues)',
        'max_issues': 500,
        'checkpoint': 'checkpoint_recent.json'
    },
    'full': {
        'description': 'All issues (50k+, takes hours)',
        'max_issues': None,
        'checkpoint': 'checkpoint_full.json'
    }
}


def run_with_config(config_name: str, use_checkpoint: bool = True, 
                   ignore_visit_cache: bool = False, clear_cache: bool = False,
                   skip_images_for_now: bool = False, use_api: bool = False):
    """Run scraper with a predefined configuration."""
    if config_name not in CONFIGURATIONS:
        print(f"[X] Unknown configuration: {config_name}")
        print(f"Available: {', '.join(CONFIGURATIONS.keys())}")
        return
    
    config = CONFIGURATIONS[config_name]
    output_dir = get_pdf_output_dir(config_name)
    
    print(f"🚀 Running configuration: {config_name}")
    print(f"   {config['description']}")
    print(f"   PDFs will be saved to: {output_dir}")
    if use_api:
        print(f"   🚀 Using Redmine API (faster, no rate limits!)")
    else:
        print(f"   🐌 Using SLOW mode to avoid rate limits (30s delays)")
    print()
    
    logger = setup_logging(
        log_level=logging.DEBUG,
        log_file=f"redmine_{config_name}.log"
    )
    
    output_handler = PdfOutputHandler(
        tmp_dir=output_dir,
        logger=logger
    )
    
    if use_api:
        # NEW: Use API-based scraper (NO SELENIUM!)
        from .RedmineApiHandler import RedmineApiHandler
        handler = RedmineApiHandler(
            logger=logger,
            output_handler=output_handler,
            checkpoint_file=config['checkpoint'] if use_checkpoint else None,
            use_checkpoint=use_checkpoint,
            skip_images_for_now=skip_images_for_now,
            request_delay=2.0  # Much faster - API allows more requests
        )
        # NEW: Set html2text engine for API handler output (if supported)
        try:
            import html2text
            html2text_engine = html2text.HTML2Text()
            html2text_engine.ignore_links = True
            html2text_engine.ignore_images = True
            if hasattr(output_handler, "set_engine"):
                output_handler.set_engine(html2text_engine)
        except ImportError:
            logger.warning("html2text not available, skipping engine setup")
    else:
        # OLD: Use Selenium-based scraper (gets rate limited)
        handler = RedmineIssuesHandler(
            logger=logger,
            output_handler=output_handler,
            max_pages=None,
            checkpoint_file=config['checkpoint'] if use_checkpoint else None,
            use_checkpoint=use_checkpoint,
            skip_images_for_now=skip_images_for_now,
            scrape_delay=60.0,
            pdf_delay=20.0,
            use_requests_for_lists=True
        )
    
    try:
        handler.start()
    except KeyboardInterrupt:
        logger.info("⏸️  Interrupted by user")
    
    logger.info("✅ Done!")


if __name__ == "__main__":
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='Redmine Issues Scraper')
    parser.add_argument('config', nargs='?', help='Configuration name to run')
    parser.add_argument('--use-checkpoint', type=lambda x: x.lower() != 'false', 
                       default=True, help='Use checkpoint file (default: true)')
    parser.add_argument('--text-first', action='store_true',
                       help='Skip issues with images for now (text-only mode)')
    parser.add_argument('--use-api', action='store_true',
                       help='Use Redmine JSON API instead of web scraping (faster, more reliable)')
    parser.add_argument('--cleanup-before', type=str,
                       help='Clean up PDFs for issues BEFORE this number')
    parser.add_argument('--cleanup-empty', action='store_true',
                       help='Find and clean up empty/corrupt PDFs (interactive)')
    parser.add_argument('--min-size', type=int, default=1,
                       help='Minimum PDF size in KB for --cleanup-empty (default: 1)')
    parser.add_argument('--reset-offset', action='store_true',
                       help='Reset to page 1 while keeping processed issues list')
    parser.add_argument('--test-api', action='store_true',
                       help='Test what data the Redmine API returns')
    
    args = parser.parse_args()
    
    # NEW: Reset offset to page 1
    if args.reset_offset:
        checkpoint_file = 'checkpoint_full.json'
        if Path(checkpoint_file).exists():
            with open(checkpoint_file, 'r') as f:
                data = json.load(f)
            
            data['current_offset'] = 0
            data['timestamp'] = datetime.now().isoformat()
            
            with open(checkpoint_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            print(f"✅ Reset checkpoint to page 1 (kept {len(data.get('processed_issues', []))} processed issues)")
        else:
            print("❌ No checkpoint file found")
        sys.exit(0)
    
    # NEW: Test API to see what data is available
    if args.test_api:
        import requests
        import json
        
        print("🔍 Testing Redmine API to see available data...\n")
        
        # Test 1: Get a single issue with full details
        print("Test 1: Fetching issue #43388 (latest) with all includes...")
        url = "https://www.redmine.org/issues/43388.json"
        params = {'include': 'journals,attachments,relations,changesets,watchers'}
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            print(f"✅ Success! Here's what's available:\n")
            print(json.dumps(data, indent=2)[:2000])  # First 2000 chars
            print("\n... (truncated for brevity)\n")
            
            # Check what's included
            issue = data.get('issue', {})
            print("📋 Available fields:")
            for key in sorted(issue.keys()):
                value = issue[key]
                if isinstance(value, list):
                    print(f"  - {key}: [{len(value)} items]")
                elif isinstance(value, dict):
                    print(f"  - {key}: {{{', '.join(value.keys())}}}")
                else:
                    print(f"  - {key}: {type(value).__name__}")
            
            # Check journals (comments)
            if 'journals' in issue:
                print(f"\n💬 Found {len(issue['journals'])} journal entries (comments/updates)")
                if issue['journals']:
                    j = issue['journals'][0]
                    print(f"   Example journal fields: {list(j.keys())}")
            
            # Check attachments
            if 'attachments' in issue:
                print(f"\n📎 Found {len(issue['attachments'])} attachments")
                if issue['attachments']:
                    a = issue['attachments'][0]
                    print(f"   Example attachment fields: {list(a.keys())}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
        
        sys.exit(0)
    
    # Handle cleanup commands
    if args.cleanup_empty:
        cleanup_empty_pdfs('checkpoint_full.json', min_size_kb=args.min_size)
        sys.exit(0)
    
    if args.cleanup_before:
        cleanup_pdfs_before_issue('checkpoint_full.json', args.cleanup_before)
        sys.exit(0)
    
    if args.config:
        run_with_config(args.config, 
                       use_checkpoint=args.use_checkpoint,
                       skip_images_for_now=args.text_first,
                       use_api=args.use_api)
    else:
        print("Redmine Scraper - Usage:")
        print()
        print("  python -m Code.WebscrapingService.src.SiteHandlers.redmine_config <config>")
        print()
        print("Available configurations:")
        for name, cfg in CONFIGURATIONS.items():
            print(f"  {name:12} - {cfg['description']}")
        print()
        print("Options:")
        print("  --use-checkpoint=false       Disable checkpoint file")
        print("  --text-first                 Skip issues with images (text-only mode)")
        print("  --test-api                   Test what data Redmine API provides")
        print("  --cleanup-before=ISSUE_NUM   Clean up PDFs for issues < ISSUE_NUM")
        print("  --cleanup-empty              Find and remove empty PDFs (interactive)")
        print("  --min-size=N                 Min PDF size in KB for --cleanup-empty (default: 1)")
        print("  --text-first                 Skip issues with images (text-only mode)")
        print()
        print("Examples:")
        print("  # Run with Tor for anonymity")
        print("  python -m Code.WebscrapingService.src.SiteHandlers.redmine_config full --tor")
        print()
        print("Examples:")
        print("  # Run with Tor for anonymity")
        print("  python -m Code.WebscrapingService.src.SiteHandlers.redmine_config full --tor")
        print()
        print("  # Text-first mode with Tor")
        print("  python -m Code.WebscrapingService.src.SiteHandlers.redmine_config full --text-first --tor")