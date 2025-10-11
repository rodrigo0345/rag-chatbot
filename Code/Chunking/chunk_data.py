import sys

from pdf_chunking import PDFChunker
from pinecone_utils import pinecone_upload


def main(args):
    #pdf_path = "C:\\Users\\dark9\\Desktop\\UM\\UCs\\5Ano1Semestre\\PI\\helpdesk-chatbot\\Data\\KeepDoc\\MU17976.7 - Manual de utilização do Koha.pdf"
    doc_path = "../../Data/KeepDoc/"
    file_name = "MU17976.7 - Manual de utilização do Koha.pdf"

    chunker = PDFChunker()
    chunks = chunker.parse_document(f"{doc_path}{file_name}", chunk_size=1000, chunk_overlap=250)

    #Maybe add logic to duplicates
    pinecone_upload(file_name,chunks)

if __name__ == "__main__":
    main(sys.argv)