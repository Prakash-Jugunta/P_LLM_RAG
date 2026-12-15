import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from vector_store.vector_store import VectorStore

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

        vectorStore=VectorStore()
        vectorStore.add(self.documents,self.document_embeddings)
        results=vectorStore.retreive(query_embedding)
        return results