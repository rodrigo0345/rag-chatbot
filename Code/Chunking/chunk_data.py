import argparse
import concurrent.futures
from pathlib import Path

from sentence_transformers import SentenceTransformer
from tqdm import tqdm

from Code.Chunking.PDF_Chunker import PDFChunker
from Code.Chunking.pinecone_utils import pinecone_upload, remove_pinecone_db, get_pinecone_connection

from Code.Chunking.chunking_utils import keep_manual_cleaning


def single_pdf_chunking(path, index, chunker, special_cleaning_funcs, model=None, debug=False, **kwargs):
    # path is object not string
    path_in_str = str(path)
    filename = path_in_str.split("\\")[-1]

    try:
        cleaning_func = special_cleaning_funcs.get(filename)
        chunks = chunker.parse_document(path_in_str, cleaning_func=cleaning_func, **kwargs)
        pinecone_upload(index, filename, chunks, model=model, debug=debug)

        return 'success', filename
    except Exception as e:
        return 'error', filename, e


def pdf_chunking(index, directory, special_cleaning_funcs, model=None, max_workers=4, debug=False, **kwargs):
    pathlist = Path(directory).rglob('*.pdf')
    chunker = PDFChunker()

    pathlist = [path for path in pathlist]

    if model is None:
        for path in pathlist:
            print(path)
            single_pdf_chunking(path, index, chunker, special_cleaning_funcs, model=model, debug=debug, **kwargs)

    else:
        # ThreadPoolExecutor to read pdfs in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            # executor.submit returns a "Future" object.
            futures = [executor.submit(single_pdf_chunking, path, index, chunker, special_cleaning_funcs, model=model, debug=debug, **kwargs) for path in pathlist]

            # Use tqdm to create a progress bar
            for future in tqdm(concurrent.futures.as_completed(futures), total=len(pathlist)):
                result = future.result()
                status, filename, *details = result
                if status == 'error':
                    tqdm.write(f"ERROR on {filename}: {details[0]}")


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

    index = get_pinecone_connection(db_name, debug=False)

    model = SentenceTransformer('all-MiniLM-L6-v2')

    pdf_chunking(index, doc_path, special_cleaning_funcs, model=model, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    return


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog='Keep Data-Chunker',
                                     description='This program is used to chunk the documentation present in the --data_path directory. The program should be ran from the root directory (helpdesk-chatbot)',
                                     epilog='The results of running this code can be seen in the updated --rag_db agentUtils')

    parser.add_argument('--chunk_size', help='The final size for each chunk of data', nargs='?', default=200, const=200, type=int)
    parser.add_argument('--chunk_overlap', help='The final overlap size on each chunk of data', nargs='?', default=50, const=50, type=int)
    parser.add_argument('--data_path', help='The path where the data retrieved from', nargs='?', default="./Data", const="./Data", type=str)
    parser.add_argument('--rag_db', help='The name of the RAG agentUtils where the results will be stored', nargs='?', default="koha", const="koha", type=str)
    parser.add_argument('--clean_db', help='If you want to clean the current data in the rag agentUtils before inserting the new one', nargs='?', default='True', const='True', type=str)
    parser_args = parser.parse_args()

    main(parser_args)
