from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
from chunking.chunker import Chunker

#Initialize embedding model
embedding_model=EmbeddingModel()

#Initialize retriever model
retriever=Retriever(embedding_model)

#Initialize chunker model
chunker=Chunker()

#Sample sentences
documents=[
    "Machine learning helps computers learn from data.",
    "RAG stands for Retrieval Augmented Generated.",
    "Embeddings convert text into numerical vectors.",
    "Python is a popular programming language."
]

chunks=[]
for doc in documents:
    chunks.extend(chunker.split_text(doc))

#add documents to retriever
retriever.add_documents(chunks)

#add your query
query="What is a Retrieval Augumented Generated?"

results=retriever.retrieve(query,4)
print("Query: ",query)
print("Our results: ")
for index,result in enumerate(results):
    print(f"{index+1}. {result["document"]} : {result["similarity"]}")
