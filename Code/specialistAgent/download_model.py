import os
from sentence_transformers import SentenceTransformer

MODEL_NAME = os.getenv("EMBEDDING_MODEL")

print(f"Caching model: {MODEL_NAME}")

SentenceTransformer(MODEL_NAME)

print("Model cached sucessfully.")
