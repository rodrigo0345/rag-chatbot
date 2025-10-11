from Code.Chunking.chunker import Chunker

from langchain_community.document_loaders import PyMuPDFLoader



class PDFChunker(Chunker):
    def __init__(self):
        super().__init__()

    def parse_document(self, path, **kwargs):
        loader = PyMuPDFLoader(path)
        pdf_data = loader.load()

        return self._parse_document("".join([c.page_content for c in pdf_data]), **kwargs)
