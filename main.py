from embeddings.embedding_model import EmbeddingModel


embedding_model=EmbeddingModel()

#Sample sentences
sentences=[
    "Machine learning helps computers learn from data.",
    "RAG stands for Retrieval Augmented Generated."
    "Embeddings convert text into numerical vectors."
    "Python is a popular programming language."
]

#Generate embeddings
embeddings=embedding_model.generate_embeddings(sentences)

#display results
for sentence, embedding in zip(sentences,embeddings):
    print("sentence : ",sentence, "embedding shape : ", embedding.shape, " first 5 values: ", embeddings[:5])
print("successful")