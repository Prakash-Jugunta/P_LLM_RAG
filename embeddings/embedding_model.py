from sentence_transformers import SentenceTransformer
class EmbeddingModel:
    def __init__(self, model_name="all-MiniLM-L6-v2"):
        self.model=SentenceTransformer(model_name)
    def generate_embeddings(self, sentences):
        embeddings=self.model.encode(sentences)
        return embeddings
    def generate_embedding(self,sentence):
        embedding=self.model.encode([sentence])
        return embedding[0]