

from Code.Chunking.chunker import Chunker

from langchain_community.document_loaders import PyMuPDFLoader



class PDFChunker(Chunker):
    def __init__(self):
        super().__init__()

    def parse_document(self, path, cleaning_func=None, **kwargs):
        loader = PyMuPDFLoader(path)
        pdf_data = loader.load()

        pdf_text = "".join([c.page_content for c in pdf_data])

        # Clean text data
        pdf_text = self._clean_text(pdf_text)

        if cleaning_func is not None:
            pdf_text = cleaning_func(pdf_text)

        return self._parse_document(pdf_text, **kwargs)
