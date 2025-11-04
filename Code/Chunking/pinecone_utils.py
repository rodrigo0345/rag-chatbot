import os
import uuid

from pinecone import Pinecone , ServerlessSpec
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

class PineconeUtils:
    def __init__(self, model=None, verbose=0):
        self._verbose = verbose

        load_dotenv()
        pinecone_api_key = os.getenv("PINECONE_API_KEY")

        self._model = model

        if self._model is None:
            if self._verbose:
                print("Loading Sentence Transformer...")

            model_name = os.getenv("EMBEDDING_MODEL", 'all-MiniLM-L6-v2')
            self._model = SentenceTransformer(model_name)

            if self._verbose:
                print("Model Loaded")

        if not pinecone_api_key:
            raise ValueError("PINECONE_API_KEY not defined")

        self._pc = Pinecone(api_key=pinecone_api_key)


    def get_connection(self, db_name):
        """Configure Pinecone connection."""

        if db_name not in self._pc.list_indexes().names():
            self._pc.create_index(
                name=db_name,
                dimension=self._model.get_sentence_embedding_dimension(),
                metric='cosine',
                spec=ServerlessSpec(cloud='aws', region='us-east-1')
            )

            if self._verbose:
                print("Database created.")

        return self._pc.Index(db_name)


    def remove_db(self, db_name):
        if db_name in self._pc.list_indexes().names():
            self._pc.delete_index(db_name)


    def upload_chunks(self, index, file_name, chunks):
        if self._verbose:
            print(f"A preparar {len(chunks)} chunks para o upsert...")

        vectors_to_upsert = []
        duplicate_count = 0

        for chunk in chunks:
            embedding = self._model.encode(chunk).tolist()

            query_result = index.query(
                vector=embedding,
                top_k=1,
                include_metadata=False
            )

            is_duplicate = False
            if query_result['matches']:
                top_match_score = query_result['matches'][0]['score']
                if top_match_score > 0.980:
                    is_duplicate = True

            if is_duplicate:
                duplicate_count += 1
                continue

            chunk_id = str(uuid.uuid4())
            metadata = {'text': chunk, 'source': file_name}

            vectors_to_upsert.append({
                'id': chunk_id,
                'values': embedding,
                'metadata': metadata
            })

        if not vectors_to_upsert and self._verbose:
            print("Nenhum chunk novo para adicionar.")
            print(f"Total de duplicados encontrados e ignorados: {duplicate_count}")
            return

        batch_size = 100

        for i in range(0, len(vectors_to_upsert), batch_size):
            batch = vectors_to_upsert[i:i + batch_size]
            index.upsert(vectors=batch)

        if self._verbose:
            print("End of upload")
