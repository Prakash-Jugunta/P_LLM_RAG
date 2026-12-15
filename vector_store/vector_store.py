from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
class VectorStore:
    def __init__(self):
        self.documents=[]
        self.embeddings=[]
    def add(self, documents, embeddings):
        self.documents.extend(documents)
        self.embeddings.extend(embeddings)
    def retreive(self, query_embedding,top_k=5):
        #calculate_similarity
        similarities=cosine_similarity(
            [query_embedding],
            self.embeddings
        )[0]
        top_indices=np.argsort(similarities)[::-1][:top_k]
        results=[]
        for index in top_indices:
            results.append({
                "document":self.documents[index],
                "similarity":similarities[index]
            })
        return results
