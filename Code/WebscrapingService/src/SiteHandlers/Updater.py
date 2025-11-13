"""
PDF Metadata Updater - VERSÃO FINAL E COMPLETA

Aplica uma URL fixa a TODOS os PDFs na diretoria.
Corrigido: Inclui a definição de todas as funções auxiliares.
"""

import re
import sys
from pathlib import Path
from typing import Optional, Dict
import logging
import shutil
import argparse

try:
    import PyPDF2
    from PyPDF2 import PdfReader, PdfWriter
    PDF_SUPPORT = True
except ImportError:
    print("ERROR: PyPDF2 not installed. Install with: pip install PyPDF2")
    sys.exit(1)


# =========================================================================
# FUNÇÕES AUXILIARES E DE ATUALIZAÇÃO (CORPO COMPLETO)
# =========================================================================

def setup_logging(verbose: bool = False):
    """Setup clean logging."""
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    return logging.getLogger(__name__)


def update_pdf_metadata(pdf_path: Path, url: str, logger: logging.Logger) -> bool:
    """
    Update PDF metadata to include the URL field (Método 1: Direto).
    """
    try:
        reader = PdfReader(str(pdf_path))
        writer = PdfWriter()

        for page in reader.pages:
            writer.add_page(page)

        metadata = reader.metadata or {}
        metadata_dict = {key: metadata[key] for key in metadata if key}
        metadata_dict['/URL'] = url

        writer.add_metadata(metadata_dict)

        temp_path = pdf_path.with_suffix('.tmp')
        with open(temp_path, 'wb') as f:
            writer.write(f)

        temp_path.replace(pdf_path)
        return True

    except Exception as e:
        logger.error(f"Failed to update metadata for {pdf_path.name}: {e}")
        return False


def update_pdf_metadata_via_copy(pdf_path: Path, url: str, logger: logging.Logger) -> bool:
    """
    Update PDF metadata by creating a complete copy (Método 2: Fallback).
    """
    try:
        reader = PdfReader(str(pdf_path))
        writer = PdfWriter()

        for page in reader.pages:
            writer.add_page(page)

        metadata = reader.metadata or {}
        new_metadata = {key: metadata[key] for key in metadata if key}
        new_metadata['/URL'] = url

        writer.add_metadata(new_metadata)

        backup_path = pdf_path.with_suffix('.backup')
        new_path = pdf_path.with_suffix('.new')

        shutil.copy2(pdf_path, backup_path)

        with open(new_path, 'wb') as f:
            writer.write(f)

        new_reader = PdfReader(str(new_path))
        new_meta = new_reader.metadata

        if not new_meta or '/URL' not in new_meta or new_meta['/URL'] != url:
            logger.error(f"Copy method failed verification for {pdf_path.name}")
            new_path.unlink()
            backup_path.unlink()
            return False

        pdf_path.unlink()
        new_path.rename(pdf_path)
        backup_path.unlink()

        logger.debug(f"Successfully updated {pdf_path.name} via copy method")
        return True

    except Exception as e:
        logger.error(f"Failed copy method for {pdf_path.name}: {e}")
        try:
            backup_path = pdf_path.with_suffix('.backup')
            new_path = pdf_path.with_suffix('.new')
            if backup_path.exists(): backup_path.unlink()
            if new_path.exists(): new_path.unlink()
        except:
            pass
        return False


def verify_pdf_metadata(pdf_path: Path, logger: logging.Logger) -> Optional[str]:
    """
    Verify that PDF metadata contains URL field.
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

# A função extract_issue_id_from_filename e build_url_from_issue_id foram removidas/ignoradas,
# pois a nova lógica usa uma URL genérica.


# =========================================================================
# FUNÇÃO PRINCIPAL DE PROCESSAMENTO (LÓGICA GENÉRICA)
# =========================================================================

def process_directory(directory: Path, logger: logging.Logger, dry_run: bool,
                      base_url: str) -> Dict:
    """
    Processa TODOS os PDFs (*.pdf) e aplica a BASE_URL como metadado.
    """
    pdf_files = list(directory.glob("*.pdf")) # Procura por todos os PDFs

    if not pdf_files:
        logger.warning(f"No PDFs found in {directory}")
        return {}

    logger.info(f"Found {len(pdf_files)} PDF files to process")

    stats = {
        'total': len(pdf_files),
        'already_has_url': 0,
        'url_updated': 0,
        'errors': 0,
        'verified': 0,
        'copy_method_used': 0
    }

    failed_files = []

    # URL a ser aplicada a TODOS os ficheiros
    url = base_url.rstrip('/')

    logger.info(f"Applying the generic URL to all PDFs: {url}")

    for idx, pdf_path in enumerate(pdf_files, 1):
        if idx % 100 == 0:
            logger.info(f"Progress: {idx}/{len(pdf_files)} ({idx*100//len(pdf_files)}%)")

        try:
            # Verifica se o URL já existe (CHAMADA AGORA DEFINIDA)
            existing_url = verify_pdf_metadata(pdf_path, logger)
            if existing_url == url:
                stats['already_has_url'] += 1
                logger.debug(f"✓ {pdf_path.name} already has correct URL: {existing_url}")
                continue

            if dry_run:
                logger.info(f"[DRY RUN] Would update {pdf_path.name} with URL: {url}")
                continue

            # Attempt 1: Direct metadata update
            if update_pdf_metadata(pdf_path, url, logger):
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
    print(f"URLs updated:            {stats['url_updated']}")
    print(f"Updates verified:        {stats['verified']}")
    print(f"Copy method used:        {stats['copy_method_used']}")
    print(f"Errors:                  {stats['errors']}")

    if failed_files:
        print(f"\nFailed files ({len(failed_files)}):")
        for filename, reason in failed_files[:20]:
            print(f"  - {filename}: {reason}")
        if len(failed_files) > 20:
            print(f"  ... and {len(failed_files) - 20} more")

    print("="*60 + "\n")

    return stats


# =========================================================================
# FUNÇÃO PRINCIPAL MAIN
# =========================================================================

def main():
    """Main entry point."""


    PDF_DIRECTORY = r"C:\Users\mrjoa\IdeaProjects\helpdesk-chatbot\Code\WebscrapingService\src\SiteHandlers\output_Koha_Interface_pdfs"
    BASE_REDMINE_URL = "http://reposit.library.du.ac.bd:8080/xmlui/bitstream/handle/123456789/2348/1%20(4).pdf?sequence=1&isAllowed=y"
    # =========================================================================

    parser = argparse.ArgumentParser(
        description='Update PDF metadata with a generic URL for all files.'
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

    args = parser.parse_args()

    logger = setup_logging(args.verbose)

    # Verifica as variáveis
    if not PDF_DIRECTORY or PDF_DIRECTORY == r"C:\Temp\wiki_koha_pdfs":
        logger.error("ERROR: Please set the PDF_DIRECTORY variable in the script.")
        sys.exit(1)


    pdf_dir = Path(PDF_DIRECTORY)
    if not pdf_dir.exists():
        logger.error(f"ERROR: Directory not found: {pdf_dir}")
        sys.exit(1)

    logger.info(f"Processing ALL PDFs in: {pdf_dir}")
    logger.info(f"Applying URL to all: {BASE_REDMINE_URL}")

    if args.dry_run:
        logger.info("DRY RUN MODE - No files will be modified")

    # Process all PDFs
    stats = process_directory(pdf_dir, logger, dry_run=args.dry_run, base_url=BASE_REDMINE_URL)

    if stats.get('errors', 0) > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == '__main__':
    main()