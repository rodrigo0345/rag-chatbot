import os
import uuid

from pinecone import Pinecone , ServerlessSpec
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

def get_pinecone_connection(db_name):
    """Configure Pinecone connection."""
    load_dotenv()

    pinecone_api_key = os.getenv("PINECONE_API_KEY")

    if not pinecone_api_key:
        raise ValueError("PINECONE_API_KEY not defined")
    pc = Pinecone(api_key=pinecone_api_key)

    if db_name not in pc.list_indexes().names():
        pc.create_index(
            name=db_name,
            dimension=384,
            metric='cosine',
            spec=ServerlessSpec(cloud='aws', region='us-east-1')
        )
        print("Database created.")

    return pc.Index(db_name)

def remove_pinecone_db(db_name):
    load_dotenv()

    pinecone_api_key = os.getenv("PINECONE_API_KEY")

    if not pinecone_api_key:
        raise ValueError("PINECONE_API_KEY not defined")
    pc = Pinecone(api_key=pinecone_api_key)

    if db_name in pc.list_indexes().names():
        pc.drop_index(db_name)

def pinecone_upload(file_name,chunks):
    print("Loading Sentence Transformer...")
    model = SentenceTransformer('all-MiniLM-L6-v2')
    print("Model Loaded")

    index = get_pinecone_connection("koha")

    print(f"A preparar {len(chunks)} chunks para o upsert...")
    vectors_to_upsert = []
    duplicate_count = 0

    for chunk in chunks:
        # fixme eliminar figuras ect
        embedding = model.encode(chunk).tolist()

        query_result = index.query(
            vector=embedding,
            top_k=1,
            include_metadata=False
        )

        is_duplicate = False
        if query_result['matches']:
            top_match_score = query_result['matches'][0]['score']
            if top_match_score > 0.999:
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

    if not vectors_to_upsert:
        print("Nenhum chunk novo para adicionar.")
        print(f"Total de duplicados encontrados e ignorados: {duplicate_count}")
        return

    batch_size = 100

    for i in range(0, len(vectors_to_upsert), batch_size):
        batch = vectors_to_upsert[i:i + batch_size]
        index.upsert(vectors=batch)

    print("End of upload")