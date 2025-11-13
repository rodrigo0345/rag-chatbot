"""
PDF Metadata Updater
Extracts issue IDs from PDF filenames and adds URL metadata.
Includes retry logic and copy-based fallback for stubborn PDFs.
"""

import re
import sys
from pathlib import Path
from typing import Optional, Dict, List, Tuple
import logging
import shutil

try:
    import PyPDF2
    from PyPDF2 import PdfReader, PdfWriter
    PDF_SUPPORT = True
except ImportError:
    print("ERROR: PyPDF2 not installed. Install with: pip install PyPDF2")
    sys.exit(1)


def setup_logging():
    """Setup clean logging."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    return logging.getLogger(__name__)


def extract_issue_id_from_filename(filename: str) -> Optional[str]:
    """
    Extract issue ID from PDF filename.
    
    Expected format: issue_redmine_{ID}_{timestamp}.pdf
    Example: issue_redmine_43388_2025-01-15_10-30-45.pdf -> 43388
    
    Returns:
        Issue ID as string, or None if not found
    """
    match = re.search(r'issue_redmine_(\d+)_', filename)
    if match:
        return match.group(1)
    return None


def extract_wiki_page_from_filename(filename: str) -> Optional[str]:
    """
    Extract wiki page name from PDF filename.
    
    Expected format: wiki_{page_name}_{timestamp}.pdf
    Example: wiki_redmineaccounts_20251110.pdf -> RedmineAccounts
    
    Returns:
        Wiki page name (capitalized), or None if not found
    """
    match = re.search(r'wiki_([a-z_]+)_\d{8}', filename)
    if match:
        page_name = match.group(1)
        # Convert "redmineaccounts" -> "RedmineAccounts"
        # Split by underscore and capitalize each part
        parts = page_name.split('_')
        capitalized = ''.join(word.capitalize() for word in parts)
        return capitalized
    return None


def build_url_from_issue_id(issue_id: str, base_url: str = "https://www.redmine.org") -> str:
    """
    Build Redmine issue URL from issue ID.
    
    Args:
        issue_id: The issue number (e.g., "43388")
        base_url: Base URL of Redmine instance (default: www.redmine.org)
    
    Returns:
        Full URL (e.g., "https://www.redmine.org/issues/43388")
    """
    return f"{base_url}/issues/{issue_id}"


def build_url_from_wiki_page(page_name: str, base_url: str = "https://www.redmine.org") -> str:
    """
    Build Redmine wiki URL from page name.
    
    Args:
        page_name: The wiki page name (e.g., "RedmineAccounts")
        base_url: Base URL of Redmine instance (default: www.redmine.org)
    
    Returns:
        Full URL (e.g., "https://www.redmine.org/projects/redmine/wiki/RedmineAccounts")
    """
    return f"{base_url}/projects/redmine/wiki/{page_name}"


def update_pdf_metadata(pdf_path: Path, url: str, logger: logging.Logger) -> bool:
    """
    Update PDF metadata to include the URL field.
    
    Returns True if successful, False otherwise.
    """
    try:
        reader = PdfReader(str(pdf_path))
        writer = PdfWriter()
        
        # Copy all pages
        for page in reader.pages:
            writer.add_page(page)
        
        # Get existing metadata and add URL
        metadata = reader.metadata or {}
        metadata_dict = {key: metadata[key] for key in metadata if key}
        metadata_dict['/URL'] = url
        
        # Update metadata
        writer.add_metadata(metadata_dict)
        
        # Write to temporary file first
        temp_path = pdf_path.with_suffix('.tmp')
        with open(temp_path, 'wb') as f:
            writer.write(f)
        
        # Replace original file
        temp_path.replace(pdf_path)
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to update metadata for {pdf_path.name}: {e}")
        return False


def update_pdf_metadata_via_copy(pdf_path: Path, url: str, logger: logging.Logger) -> bool:
    """
    Update PDF metadata by creating a complete copy with new metadata.
    
    This is a fallback method when direct metadata update fails.
    More reliable but slightly slower.
    
    Returns True if successful, False otherwise.
    """
    try:
        reader = PdfReader(str(pdf_path))
        writer = PdfWriter()
        
        # Copy all pages with their content
        for page in reader.pages:
            writer.add_page(page)
        
        # Build complete metadata dictionary
        metadata = reader.metadata or {}
        new_metadata = {}
        
        # Copy existing metadata
        for key in metadata:
            if key:
                new_metadata[key] = metadata[key]
        
        # Add URL
        new_metadata['/URL'] = url
        
        # Apply metadata
        writer.add_metadata(new_metadata)
        
        # Write to new file
        backup_path = pdf_path.with_suffix('.backup')
        new_path = pdf_path.with_suffix('.new')
        
        # Backup original
        shutil.copy2(pdf_path, backup_path)
        
        # Write new PDF
        with open(new_path, 'wb') as f:
            writer.write(f)
        
        # Verify the new file has metadata
        new_reader = PdfReader(str(new_path))
        new_meta = new_reader.metadata
        
        if not new_meta or '/URL' not in new_meta or new_meta['/URL'] != url:
            logger.error(f"Copy method failed verification for {pdf_path.name}")
            # Clean up
            new_path.unlink()
            backup_path.unlink()
            return False
        
        # Success - replace original
        pdf_path.unlink()
        new_path.rename(pdf_path)
        backup_path.unlink()
        
        logger.debug(f"Successfully updated {pdf_path.name} via copy method")
        return True
        
    except Exception as e:
        logger.error(f"Failed copy method for {pdf_path.name}: {e}")
        # Clean up any temp files
        try:
            backup_path = pdf_path.with_suffix('.backup')
            new_path = pdf_path.with_suffix('.new')
            if backup_path.exists():
                backup_path.unlink()
            if new_path.exists():
                new_path.unlink()
        except:
            pass
        return False


def verify_pdf_metadata(pdf_path: Path, logger: logging.Logger) -> Optional[str]:
    """
    Verify that PDF metadata contains URL field.
    
    Returns the URL if present, None otherwise.
    """
    try:
        reader = PdfReader(str(pdf_path))
        metadata = reader.metadata
        
        if metadata and '/URL' in metadata:
            return metadata['/URL']
        
        return None
        
    except Exception as e:
        logger.debug(f"Failed to verify metadata for {pdf_path.name}: {e}")
        return None


def extract_url_from_pdf_text(pdf_path: Path, logger: logging.Logger) -> Optional[str]:
    """
    Extract URL from PDF text content (for Koha docs and similar).
    
    Looks for pattern:
        Title: ...
        URL: https://...
        Date: ...
    
    Returns:
        URL string if found and valid, None otherwise
    """
    try:
        reader = PdfReader(str(pdf_path))
        
        # Read first few pages (URL is usually on page 1)
        text = ""
        for page_num in range(min(3, len(reader.pages))):
            text += reader.pages[page_num].extract_text()
        
        # Look for URL between "Title:" and "Date:"
        # Pattern: URL: <anything until we hit Date:>
        pattern = r'URL:\s*([^\n]+?)(?:\s+Date:|$)'
        match = re.search(pattern, text, re.MULTILINE | re.DOTALL)
        
        if not match:
            return None
        
        # Extract and clean URL
        url_raw = match.group(1).strip()
        
        # Remove common PDF artifacts
        # - Extra spaces
        # - Line breaks
        # - Hyphens at line breaks
        url_cleaned = re.sub(r'\s+', '', url_raw)  # Remove ALL whitespace
        url_cleaned = re.sub(r'-(?=[a-z])', '', url_cleaned)  # Remove hyphens before lowercase (line breaks)
        
        # Validate URL format
        if not url_cleaned.startswith('http'):
            # Try adding https://
            if url_cleaned.startswith('www.') or '.' in url_cleaned:
                url_cleaned = f'https://{url_cleaned}'
            else:
                return None
        
        # Basic URL validation
        if not re.match(r'https?://[^\s]+', url_cleaned):
            return None
        
        # Optional: Verify URL is reachable (can be slow for 23k PDFs!)
        # Uncomment if you want to validate URLs
        # try:
        #     response = requests.head(url_cleaned, timeout=5, allow_redirects=True)
        #     if response.status_code >= 400:
        #         logger.warning(f"URL returned {response.status_code}: {url_cleaned}")
        #         return None
        # except:
        #     return None
        
        return url_cleaned
    
    except Exception as e:
        logger.debug(f"Failed to extract URL from text in {pdf_path.name}: {e}")
        return None


def extract_url_from_filename_or_text(pdf_path: Path, logger: logging.Logger) -> Optional[str]:
    """
    Try to extract URL from:
    1. Filename (Redmine issues/wiki)
    2. PDF text content (Koha docs)
    
    Returns URL or None.
    """
    filename = pdf_path.name
    
    # Try Redmine issue format
    issue_id = extract_issue_id_from_filename(filename)
    if issue_id:
        return build_url_from_issue_id(issue_id)
    
    # Try Redmine wiki format
    wiki_page = extract_wiki_page_from_filename(filename)
    if wiki_page:
        return build_url_from_wiki_page(wiki_page)
    
    # Try extracting from PDF text (Koha docs, etc.)
    return extract_url_from_pdf_text(pdf_path, logger)


def check_pdf_metadata(directory: Path, logger: logging.Logger, sample_size: int = 20) -> None:
    """
    Check PDF metadata and show detailed statistics.
    
    Args:
        directory: Directory containing PDFs
        logger: Logger instance
        sample_size: Number of PDFs to show in detail
    """
    # NEW: Support all PDF types
    issue_pdfs = list(directory.glob("issue_redmine_*.pdf"))
    wiki_pdfs = list(directory.glob("wiki_*.pdf"))
    koha_pdfs = list(directory.glob("documentation_koha_*.pdf"))
    other_pdfs = [p for p in directory.glob("*.pdf") 
                  if p not in issue_pdfs and p not in wiki_pdfs and p not in koha_pdfs]
    
    pdf_files = issue_pdfs + wiki_pdfs + koha_pdfs + other_pdfs
    
    if not pdf_files:
        logger.warning(f"No PDFs found in {directory}")
        return
    
    logger.info(f"Found {len(pdf_files)} PDF files")
    logger.info(f"  - {len(issue_pdfs)} issue PDFs")
    logger.info(f"  - {len(wiki_pdfs)} wiki PDFs")
    logger.info(f"  - {len(koha_pdfs)} Koha PDFs")
    if other_pdfs:
        logger.info(f"  - {len(other_pdfs)} other PDFs")
    
    # Statistics
    stats = {
        'total': len(pdf_files),
        'has_url': 0,
        'missing_url': 0,
        'has_title': 0,
        'has_author': 0,
        'has_subject': 0,
        'has_creator': 0,
        'has_producer': 0,
        'url_matches_content': 0,
        'url_mismatch': 0,
        'corrupt_pdfs': 0,
        'empty_pdfs': 0,
    }
    
    # Detailed samples
    with_url_samples = []
    without_url_samples = []
    mismatch_samples = []
    
    print("\n" + "="*80)
    print("PDF METADATA CHECK")
    print("="*80)
    print(f"Checking {len(pdf_files)} PDFs...\n")
    
    for idx, pdf_path in enumerate(pdf_files, 1):
        if idx % 100 == 0:
            print(f"Progress: {idx}/{len(pdf_files)} ({idx*100//len(pdf_files)}%)")
        
        try:
            # Check file size
            size_kb = pdf_path.stat().st_size / 1024
            if size_kb < 0.5:
                stats['empty_pdfs'] += 1
                logger.debug(f"Empty PDF: {pdf_path.name} ({size_kb:.1f} KB)")
                continue
            
            # Read metadata
            reader = PdfReader(str(pdf_path))
            metadata = reader.metadata
            
            if not metadata:
                stats['missing_url'] += 1
                without_url_samples.append({
                    'filename': pdf_path.name,
                    'size_kb': size_kb,
                    'reason': 'No metadata',
                    'all_metadata': {}
                })
                continue
            
            # Collect ALL metadata fields
            all_metadata = {}
            for key in metadata:
                if key:
                    all_metadata[key] = metadata[key]
            
            # Check URL field
            has_url = '/URL' in metadata
            url_value = metadata.get('/URL', None)
            
            if has_url and url_value:
                stats['has_url'] += 1
                
                # Extract expected issue ID from filename
                match = re.search(r'issue_redmine_(\d+)_', pdf_path.name)
                if match:
                    expected_id = match.group(1)
                    expected_url = f"https://www.redmine.org/issues/{expected_id}";
                    
                    if url_value == expected_url:
                        stats['url_matches_content'] += 1
                    else:
                        stats['url_mismatch'] += 1
                        mismatch_samples.append({
                            'filename': pdf_path.name,
                            'expected': expected_url,
                            'actual': url_value,
                            'all_metadata': all_metadata
                        })
                
                with_url_samples.append({
                    'filename': pdf_path.name,
                    'url': url_value,
                    'size_kb': size_kb,
                    'all_metadata': all_metadata
                })
            else:
                stats['missing_url'] += 1
                without_url_samples.append({
                    'filename': pdf_path.name,
                    'size_kb': size_kb,
                    'reason': 'URL field missing',
                    'all_metadata': all_metadata
                })
            
            # Check other metadata fields
            if '/Title' in metadata:
                stats['has_title'] += 1
            if '/Author' in metadata:
                stats['has_author'] += 1
            if '/Subject' in metadata:
                stats['has_subject'] += 1
            if '/Creator' in metadata:
                stats['has_creator'] += 1
            if '/Producer' in metadata:
                stats['has_producer'] += 1
        
        except Exception as e:
            stats['corrupt_pdfs'] += 1
            logger.error(f"Failed to read {pdf_path.name}: {e}")
    
    # Print statistics
    print("\n" + "="*80)
    print("STATISTICS")
    print("="*80)
    print(f"Total PDFs:              {stats['total']}")
    print(f"Has URL metadata:        {stats['has_url']} ({stats['has_url']*100//stats['total'] if stats['total'] > 0 else 0}%)")
    print(f"Missing URL:             {stats['missing_url']}")
    print(f"URL matches filename:    {stats['url_matches_content']}")
    print(f"URL mismatch:            {stats['url_mismatch']}")
    print(f"Empty PDFs (<0.5KB):     {stats['empty_pdfs']}")
    print(f"Corrupt PDFs:            {stats['corrupt_pdfs']}")
    print()
    print("Other metadata fields:")
    print(f"  Has /Title:            {stats['has_title']}")
    print(f"  Has /Author:           {stats['has_author']}")
    print(f"  Has /Subject:          {stats['has_subject']}")
    print(f"  Has /Creator:          {stats['has_creator']}")
    print(f"  Has /Producer:         {stats['has_producer']}")
    
    # Show samples with URL
    if with_url_samples:
        print("\n" + "="*80)
        print(f"SAMPLE: PDFs WITH URL METADATA (showing {min(sample_size, len(with_url_samples))})")
        print("="*80)
        for sample in with_url_samples[:sample_size]:
            print(f"\n📄 {sample['filename']}")
            print(f"   Size: {sample['size_kb']:.1f} KB")
            print(f"   URL:  {sample['url']}")
            print(f"   ALL METADATA FIELDS:")
            for key, value in sample['all_metadata'].items():
                # Truncate long values
                value_str = str(value)
                if len(value_str) > 100:
                    value_str = value_str[:100] + "..."
                print(f"      {key}: {value_str}")
    
    # Show samples without URL
    if without_url_samples:
        print("\n" + "="*80)
        print(f"SAMPLE: PDFs WITHOUT URL METADATA (showing {min(sample_size, len(without_url_samples))})")
        print("="*80)
        for sample in without_url_samples[:sample_size]:
            print(f"\n❌ {sample['filename']}")
            print(f"   Size:   {sample['size_kb']:.1f} KB")
            print(f"   Reason: {sample['reason']}")
            if sample['all_metadata']:
                print(f"   ALL METADATA FIELDS:")
                for key, value in sample['all_metadata'].items():
                    value_str = str(value)
                    if len(value_str) > 100:
                        value_str = value_str[:100] + "..."
                    print(f"      {key}: {value_str}")
            else:
                print(f"   (No metadata at all)")
    
    # Show mismatches
    if mismatch_samples:
        print("\n" + "="*80)
        print(f"SAMPLE: URL MISMATCHES (showing {min(sample_size, len(mismatch_samples))})")
        print("="*80)
        for sample in mismatch_samples[:sample_size]:
            print(f"\n⚠️  {sample['filename']}")
            print(f"   Expected: {sample['expected']}")
            print(f"   Actual:   {sample['actual']}")
            print(f"   ALL METADATA FIELDS:")
            for key, value in sample['all_metadata'].items():
                value_str = str(value)
                if len(value_str) > 100:
                    value_str = value_str[:100] + "..."
                print(f"      {key}: {value_str}")
    
    # Recommendations
    print("\n" + "="*80)
    print("RECOMMENDATIONS")
    print("="*80)
    if stats['missing_url'] > 0:
        print(f"✅ Run the script to add URL metadata to {stats['missing_url']} PDFs")
    if stats['url_mismatch'] > 0:
        print(f"⚠️  {stats['url_mismatch']} PDFs have mismatched URLs - may need correction")
    if stats['empty_pdfs'] > 0:
        print(f"🗑️  {stats['empty_pdfs']} empty PDFs should be deleted (use --cleanup-empty)")
    if stats['corrupt_pdfs'] > 0:
        print(f"❌ {stats['corrupt_pdfs']} corrupt PDFs need attention")
    
    if stats['missing_url'] == 0 and stats['url_mismatch'] == 0:
        print("✅ All PDFs have correct URL metadata!")
    
    print("="*80 + "\n")


def process_directory(directory: Path, logger: logging.Logger, dry_run: bool = False, 
                     base_url: str = "https://www.redmine.org", limit: int = None) -> Dict:
    """
    Process all PDFs in directory and update metadata.
    
    Returns summary statistics.
    """
    # NEW: Support Redmine issues, wiki, AND generic PDFs (Koha, etc.)
    issue_pdfs = list(directory.glob("issue_redmine_*.pdf"))
    wiki_pdfs = list(directory.glob("wiki_*.pdf"))
    koha_pdfs = list(directory.glob("documentation_koha_*.pdf"))
    other_pdfs = [p for p in directory.glob("*.pdf") 
                  if p not in issue_pdfs and p not in wiki_pdfs and p not in koha_pdfs]
    
    pdf_files = issue_pdfs + wiki_pdfs + koha_pdfs + other_pdfs
    
    # NEW: Apply limit if specified
    if limit and limit > 0:
        logger.info(f"⚠️  Limiting to first {limit} PDFs")
        pdf_files = pdf_files[:limit]
    
    if not pdf_files:
        logger.warning(f"No PDFs found in {directory}")
        return {}
    
    logger.info(f"Found {len(pdf_files)} PDF files to process")
    logger.info(f"  - {len(issue_pdfs)} issue PDFs (Redmine)")
    logger.info(f"  - {len(wiki_pdfs)} wiki PDFs (Redmine)")
    logger.info(f"  - {len(koha_pdfs)} Koha documentation PDFs")
    if other_pdfs:
        logger.info(f"  - {len(other_pdfs)} other PDFs")
    
    stats = {
        'total': len(pdf_files),
        'already_has_url': 0,
        'url_extracted': 0,
        'url_from_text': 0,  # NEW
        'url_updated': 0,
        'url_not_found': 0,
        'errors': 0,
        'verified': 0,
        'retry_success': 0,
        'copy_method_used': 0
    }
    
    failed_files = []
    
    for idx, pdf_path in enumerate(pdf_files, 1):
        if idx % 100 == 0:
            logger.info(f"Progress: {idx}/{len(pdf_files)} ({idx*100//len(pdf_files)}%)")
        
        try:
            # Check if URL already in metadata
            existing_url = verify_pdf_metadata(pdf_path, logger)
            if existing_url:
                stats['already_has_url'] += 1
                logger.debug(f"✓ {pdf_path.name} already has URL: {existing_url}")
                continue
            
            # NEW: Try to extract URL (from filename OR text content)
            url = extract_url_from_filename_or_text(pdf_path, logger)
            
            if not url:
                stats['url_not_found'] += 1
                logger.warning(f"✗ Could not extract URL from {pdf_path.name}")
                failed_files.append((pdf_path.name, "No URL found in filename or text"))
                continue
            
            # Track extraction method
            if pdf_path.name.startswith('documentation_koha'):
                stats['url_from_text'] += 1
                logger.debug(f"→ Extracted URL from text for {pdf_path.name}: {url}")
            
            stats['url_extracted'] += 1
            
            if dry_run:
                logger.info(f"[DRY RUN] Would update {pdf_path.name} with URL: {url}")
                continue
            
            # Attempt 1: Direct metadata update
            if update_pdf_metadata(pdf_path, url, logger):
                # Verify it worked
                verified_url = verify_pdf_metadata(pdf_path, logger)
                if verified_url == url:
                    stats['url_updated'] += 1
                    stats['verified'] += 1
                    logger.info(f"✓ Updated {pdf_path.name}")
                    continue
                else:
                    logger.warning(f"⚠ Direct update verification failed for {pdf_path.name}, retrying...")
            else:
                logger.warning(f"⚠ Direct update failed for {pdf_path.name}, retrying...")
            
            # Attempt 2: Retry direct update once more
            if update_pdf_metadata(pdf_path, url, logger):
                verified_url = verify_pdf_metadata(pdf_path, logger)
                if verified_url == url:
                    stats['url_updated'] += 1
                    stats['verified'] += 1
                    stats['retry_success'] += 1
                    logger.info(f"✓ Updated {pdf_path.name} (retry)")
                    continue
            
            # Attempt 3: Use copy method as fallback
            logger.info(f"→ Using copy method for {pdf_path.name}")
            if update_pdf_metadata_via_copy(pdf_path, url, logger):
                verified_url = verify_pdf_metadata(pdf_path, logger)
                if verified_url == url:
                    stats['url_updated'] += 1
                    stats['verified'] += 1
                    stats['copy_method_used'] += 1
                    logger.info(f"✓ Updated {pdf_path.name} (copy method)")
                else:
                    stats['errors'] += 1
                    logger.error(f"✗ Copy method verification failed for {pdf_path.name}")
                    failed_files.append((pdf_path.name, "Copy method verification failed"))
            else:
                stats['errors'] += 1
                failed_files.append((pdf_path.name, "All update methods failed"))
        
        except Exception as e:
            stats['errors'] += 1
            logger.error(f"Error processing {pdf_path.name}: {e}")
            failed_files.append((pdf_path.name, str(e)))
    
    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Total PDFs:              {stats['total']}")
    print(f"Already had URL:         {stats['already_has_url']}")
    print(f"URLs extracted:          {stats['url_extracted']}")
    print(f"  - From filename:       {stats['url_extracted'] - stats['url_from_text']}")
    print(f"  - From text:           {stats['url_from_text']}")
    print(f"URLs updated:            {stats['url_updated']}")
    print(f"Updates verified:        {stats['verified']}")
    print(f"Retry successes:         {stats['retry_success']}")
    print(f"Copy method used:        {stats['copy_method_used']}")
    print(f"URLs not found:          {stats['url_not_found']}")
    print(f"Errors:                  {stats['errors']}")
    
    if failed_files:
        print(f"\nFailed files ({len(failed_files)}):")
        for filename, reason in failed_files[:20]:
            print(f"  - {filename}: {reason}")
        if len(failed_files) > 20:
            print(f"  ... and {len(failed_files) - 20} more")
    
    print("="*60 + "\n")
    
    return stats


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Update PDF metadata with URLs built from filenames'
    )
    parser.add_argument(
        'directory',
        nargs='?',
        help='Directory containing PDFs (default: from redmine_config)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be done without modifying files'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Show detailed logging'
    )
    parser.add_argument(
        '--base-url',
        default='https://www.redmine.org',
        help='Base URL for Redmine instance (only used for Redmine wiki/issue PDFs)'
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Check PDF metadata and show statistics (no modifications)'
    )
    parser.add_argument(
        '--sample-size',
        type=int,
        default=20,
        help='Number of sample PDFs to show in --check mode (default: 20)'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='Process only first N PDFs (for testing)'
    )
    
    args = parser.parse_args()
    
    logger = setup_logging()
    if args.verbose:
        logger.setLevel(logging.DEBUG)
    
    # Get directory
    if args.directory:
        pdf_dir = Path(args.directory)
    else:
        try:
            from .redmine_config import get_pdf_output_dir
            pdf_dir = Path(get_pdf_output_dir())
        except ImportError:
            print("ERROR: Could not import redmine_config. Please specify directory manually.")
            sys.exit(1)
    
    if not pdf_dir.exists():
        print(f"ERROR: Directory not found: {pdf_dir}")
        sys.exit(1)
    
    # Check mode
    if args.check:
        logger.info(f"Checking PDFs in: {pdf_dir}")
        check_pdf_metadata(pdf_dir, logger, sample_size=args.sample_size)
        sys.exit(0)
    
    # Normal mode - NEW: Only log base URL if processing Redmine PDFs
    logger.info(f"Processing PDFs in: {pdf_dir}")
    
    # Quick scan to determine PDF types
    has_redmine = any(pdf_dir.glob("issue_redmine_*.pdf")) or any(pdf_dir.glob("wiki_*.pdf"))
    has_koha = any(pdf_dir.glob("documentation_koha_*.pdf"))
    
    if has_redmine:
        logger.info(f"Base URL for Redmine PDFs: {args.base_url}")
    
    if has_koha:
        logger.info(f"Will extract URLs from Koha PDF text content")
    
    if args.dry_run:
        logger.info("DRY RUN MODE - No files will be modified")
    
    if args.limit:
        logger.info(f"⚠️  LIMIT MODE: Processing only first {args.limit} PDFs")
    
    # Process all PDFs
    stats = process_directory(
        pdf_dir, 
        logger, 
        dry_run=args.dry_run, 
        base_url=args.base_url,
        limit=args.limit
    )
    
    # Exit code based on results
    if stats.get('errors', 0) > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == '__main__':
    main()
