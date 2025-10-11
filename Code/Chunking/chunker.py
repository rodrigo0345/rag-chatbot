import abc

from langchain.text_splitter import RecursiveCharacterTextSplitter


class Chunker(abc.ABC):
    def __init__(self):
        super().__init__()

    @staticmethod
    def _parse_document(text, **kwargs):
        text_splitter = RecursiveCharacterTextSplitter(**kwargs)
        return text_splitter.split_text(text)

    @abc.abstractmethod
    def parse_document(self, path):
        pass
