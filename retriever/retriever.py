import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

class Retriever:
    def __init__(self, embedding_model):
        self.embedding_model=embedding_model

        #store the original_documents
        self.documents=[]

        #Store document embeddings
        self.document_embeddings=None
    def add_documents(self, documents):
        self.documents=documents
        self.document_embeddings=(
            self.embedding_model.generate_embeddings(documents)
        )
        print(f"Succcessfully added {len(documents)} documents!")
    def retrieve(self, query, top_k=1):

        query_embedding=self.embedding_model.generate_embedding(query)
        #calculate the cosine similarity
        similarities=cosine_similarity(
            [query_embedding],
            self.document_embeddings
        )[0]
        print("Log: ",similarities)
        top_indices=np.argsort(similarities)[::-1][:top_k]
        #collect the most relevant documents
        results=[]
        for index in top_indices:
            results.append({
                "document":self.documents[index],
                "similarity": float(similarities[index])
            })
        return results