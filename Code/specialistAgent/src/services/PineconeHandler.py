import json

from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
import os

from sentence_transformers import SentenceTransformer


class PineconeHandler:
    def __init__(self, apiKey, indexName, topK, targetThreshold, minimumThreshold, maxHierarchyLevel):
        load_dotenv()

        # Pinecone config
        self.pc = Pinecone(api_key=apiKey)
        self.indexName = indexName

        self.targetThreshold = targetThreshold
        self.minimumThreshold=minimumThreshold
        self.maxHierarchyLevel=maxHierarchyLevel
        self.topK=topK

        print("Loading Sentence Transformer...")
        self._model = SentenceTransformer(os.getenv("EMBEDDING_MODEL"))
        print("Model Loaded")

        self.index = self.getIndex()
    def getIndex(self):
        existingIndexes = [index["name"] for index in self.pc.list_indexes()]

        if self.indexName not in existingIndexes:
            print("Index not found. Creating it...")
            self.pc.create_index(
                name=self.indexName,
                dimension=self._model.get_sentence_embedding_dimension(),
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )

        return self.pc.Index(self.indexName)

    # Query the index 
    def query(self, queryText):
        query_embedding = self._model.encode(queryText).tolist()

        finalResults = []

        for currentHierachyLevel in range(1, self.maxHierarchyLevel + 1):
            print(f"Searching hierarchy level {currentHierachyLevel}...")

            results = self.index.query(
                vector=query_embedding,
                top_k=self.topK,
                include_values=False,
                include_metadata=True,
            )

            matches = results.get("matches", [])
            if not matches:
                print(f"No results at level {currentHierachyLevel}...")
                continue

            matches.sort(key=lambda x: x["score"], reverse=True)
            for match in matches:
                
                # If we already have topK results above threshold, ignore this
                if len(finalResults) < self.topK:
                    finalResults.append(match)
                    
                else:
                    # If we already have topK results, check lowest score of current finalResults list
                    lowest = min(finalResults, key=lambda x: x["score"])

                    # Only replace the lowest scoring match if the new match is better and out of threshold scope
                    if match["score"] > lowest["score"] and lowest["score"] < self.targetThreshold:
                        finalResults.remove(lowest)
                        finalResults.append(match)

            # Stop if all finalResults are above threshold and we have enough
            if len(finalResults) == self.topK and all(r["score"] >= self.targetThreshold for r in finalResults):
                print("All required results found. Stopping.")
                break
            else:
                print("Not good enough results yet, checking deeper hierarchy...")

        # Sort results by score descending
        finalResults.sort(key=lambda x: x["score"], reverse=True)
        
        # Filter by minimum accepted threshold values
        finalResults = [x for x in finalResults if x["score"] >= self.minimumThreshold]

        # Build response
        responseBuilder = ""
        for match in finalResults:
            responseBuilder += f"Text: {match['metadata'].get('text')}\n"

            source = match['metadata'].get('source')

            if source != "":
                responseBuilder += f"Source: {source}\n"
            responseBuilder += "\n"

        # Print final results
        if finalResults:
            print("\nFinal Top Matches:")
            for match in finalResults:
                print(f"Id:{match['id']}, Score:{match['score']:.4f}")
        else:
            print("No matches found.")

        return responseBuilder
        

