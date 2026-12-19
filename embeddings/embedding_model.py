from sentence_transformers import SentenceTransformer
class EmbeddingModel:
    def __init__(self, model_name="all-MiniLM-L6-v2"):
        self.model=SentenceTransformer(model_name)
    def generate_embeddings(self, documents):
        sentences=[]
        for doc in documents:
            sentences.append(doc["text"])
        embeddings=self.model.encode(sentences)
        return embeddings
    def generate_embedding(self,text):
        embedding=self.model.encode([text])
        return embedding[0]