import math
import sys

from pdf_chunking import PDFChunker


def main(args):
    pdf_path = "C:\\Users\\dark9\\Desktop\\UM\\UCs\\5Ano1Semestre\\PI\\helpdesk-chatbot\\Data\\KeepDoc\\MU17976.7 - Manual de utilização do Koha.pdf"

    chunker = PDFChunker()
    chunks = chunker.parse_document(pdf_path, chunk_size=1000, chunk_overlap=250)

    for chunk in chunks:
        print("-------------------------")
        print(chunk)


if __name__ == "__main__":
    main(sys.argv)