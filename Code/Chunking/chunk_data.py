import sys
from pathlib import Path

from pdf_chunking import PDFChunker
from pinecone_utils import pinecone_upload,remove_pinecone_db

from chunking_utils import keep_manual_cleaning


def pdf_chunking(db_name, directory, special_cleaning_funcs, **kwargs):
    pathlist = Path(directory).rglob('*.pdf')
    chunker = PDFChunker()

    for path in pathlist:
        # path is object not string
        path_in_str = str(path)
        filename = path_in_str.split("\\")[-1]

        cleaning_func = special_cleaning_funcs.get(filename)
        chunks = chunker.parse_document(path_in_str, cleaning_func=cleaning_func)

        pinecone_upload(db_name,filename, chunks)


# This file needs to be run from the root directory (helpdesk-chatbot)
def main(args):
    db_name = "koha"
    remove_pinecone_db(db_name)

    doc_path = "./Data"
    special_cleaning_funcs = {
        "MU17976.7 - Manual de utilização do Koha.pdf": keep_manual_cleaning,
    }

    pdf_chunking(db_name, doc_path, special_cleaning_funcs, chunk_size=1000, chunk_overlap=250)

    return

if __name__ == "__main__":
    main(sys.argv)