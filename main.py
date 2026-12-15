from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
from chunking.chunker import Chunker
from generator.llm import LLMGenerator
#Initialize embedding model
embedding_model=EmbeddingModel()

#Initialize retriever model
retriever=Retriever(embedding_model)

#Initialize chunker model
chunker=Chunker()

#Initialize LLM 
llm=LLMGenerator()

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

results=retriever.retrieve(query,2)
print(results)
context="\n".join(
    result['document'] for result in results
)

answer=llm.generate(context,query)
print("Query: ",query)
print("Our results: ")
print("\nUser Query:", query)
print("\nRetrieved Context:", context)
print("\nGenerated Answer:", answer)