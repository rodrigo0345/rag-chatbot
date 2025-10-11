import abc
import string
import re

from langchain.text_splitter import RecursiveCharacterTextSplitter


class Chunker(abc.ABC):
    def __init__(self):
        super().__init__()

    @staticmethod
    def _clean_text(text):
        # Transform text top lower case
        text = text.lower()

        # Whitespace Normalization
        text = text.strip() # Removes leading and trailing whitespace
        text = " ".join(text.split())

        # Remove new lines
        text = text.replace("\n", "")

        # Remove bullet points
        text = text.replace("• ", "")

        # FIXME What to do with urls?
        # Remove punctuation
        translator = str.maketrans('', '', string.punctuation)
        text = text.translate(translator)

        return text

    @staticmethod
    def _parse_document(text, **kwargs):
        text_splitter = RecursiveCharacterTextSplitter(**kwargs)
        return text_splitter.split_text(text)

    @abc.abstractmethod
    def parse_document(self, path):
        pass
