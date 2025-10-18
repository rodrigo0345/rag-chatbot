import argparse
from pathlib import Path

from Code.Chunking.PDF_Chunker import PDFChunker
from Code.Chunking.pinecone_utils import pinecone_upload,remove_pinecone_db

from Code.Chunking.chunking_utils import keep_manual_cleaning


def pdf_chunking(db_name, directory, special_cleaning_funcs, **kwargs):
    pathlist = Path(directory).rglob('*.pdf')
    chunker = PDFChunker()

    for path in pathlist:
        # path is object not string
        path_in_str = str(path)
        filename = path_in_str.split("\\")[-1]

        cleaning_func = special_cleaning_funcs.get(filename)
        chunks = chunker.parse_document(path_in_str, cleaning_func=cleaning_func, **kwargs)

        pinecone_upload(db_name,filename, chunks)


# This file needs to be run from the root directory (helpdesk-chatbot)
def main(args):
    chunk_size = args.chunk_size
    chunk_overlap = args.chunk_overlap

    db_name = args.rag_db
    doc_path = args.data_path

    clean_db = True if args.clean_db.lower() == "true" else False

    if clean_db:
        remove_pinecone_db(db_name)

    special_cleaning_funcs = {
        "MU17976.7 - Manual de utilização do Koha.pdf": keep_manual_cleaning,
    }

    pdf_chunking(db_name, doc_path, special_cleaning_funcs, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    return

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog='Keep Data-Chunker',
                                     description='This program is used to chunk the documentation present in the --data_path directory. The program should be ran from the root directory (helpdesk-chatbot)',
                                     epilog='The results of running this code can be seen in the updated --rag_db database')

    parser.add_argument('--chunk_size', help='The final size for each chunk of data', nargs='?', default=200, const=200, type=int)
    parser.add_argument('--chunk_overlap', help='The final overlap size on each chunk of data', nargs='?', default=50, const=50, type=int)
    parser.add_argument('--data_path', help='The path where the data retrieved from', nargs='?', default="./Data", const="./Data", type=str)
    parser.add_argument('--rag_db', help='The name of the RAG database where the results will be stored', nargs='?', default="koha", const="koha", type=str)
    parser.add_argument('--clean_db', help='If you want to clean the current data in the rag database before inserting the new one', nargs='?', default='True', const='True', type=str)
    parser_args = parser.parse_args()

    main(parser_args)
