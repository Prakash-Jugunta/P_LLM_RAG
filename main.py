from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
#Initialize embedding model
embedding_model=EmbeddingModel()
#Initialize retriever model
retriever=Retriever(embedding_model)

#Sample sentences
documents=[
    "Machine learning helps computers learn from data.",
    "RAG stands for Retrieval Augmented Generated.",
    "Embeddings convert text into numerical vectors.",
    "Python is a popular programming language."
]

#add documents to retriever
retriever.add_documents(documents)

#add your query
query="What is a Retrieval Augumented Generated?"

results=retriever.retrieve(query,1)
print("Query: ",query)
print("Our results: ")
for index,result in enumerate(results):
    print(f"{index+1}. {result["document"]} : {result["similarity"]}")
