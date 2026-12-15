from sklearn.metrics.pairwise import cosine_similarity
import faiss
import numpy as np
class VectorStore:
    def __init__(self, dimension):
        self.documents=[]
        self.index=faiss.IndexFlatIP(dimension)
    def add(self, documents, embeddings):
        self.documents.extend(documents)

        embeddings=np.array(embeddings,dtype=np.float32)

        # Normalize embeddings for cosine similarity
        faiss.normalize_L2(embeddings)
        self.index.add(embeddings)
        
    def retreive(self, query_embedding,top_k=5):
        #calculate_similarity
        query_embedding=np.array(
            [query_embedding],
            dtype=np.float32
        )
        faiss.normalize_L2(query_embedding)
        similarities, indices = self.index.search(
            query_embedding,
            min(top_k, len(self.documents))
        )
        results=[]
        for similarity, index in zip(similarities[0],indices[0]):
            results.append({
                "document":self.documents[index],
                "similarity":float(similarity)
            })
        return results
