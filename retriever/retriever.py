from vector_store.vector_store import VectorStore

class Retriever:
    def __init__(self, embedding_model):
        self.embedding_model=embedding_model
        dimension=len(embedding_model.generate_embedding("test"))
        self.vectorStore=VectorStore(dimension)
        #store the original_documents
        self.documents=[]

        #Store document embeddings
        self.document_embeddings=[]
    def add_documents(self, documents):
        self.documents.extend(documents)
        embeddings=self.embedding_model.generate_embeddings(documents)
        self.document_embeddings.extend(embeddings)
        self.vectorStore.add(documents,embeddings)
        print(f"Succcessfully added {len(documents)} documents!")
    def retrieve(self, query, top_k=1):

        query_embedding=self.embedding_model.generate_embedding(query)
        results=self.vectorStore.retreive(query_embedding,top_k)
        return results