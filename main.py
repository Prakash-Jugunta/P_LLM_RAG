from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
from chunking.chunker import Chunker
from generator.llm import LLMGenerator
from document_loader.loader import DocumentLoader

#Initialize document loader
documentLoader=DocumentLoader()

#Initialize embedding model
embedding_model=EmbeddingModel()

#Initialize retriever model
retriever=Retriever(embedding_model)

#Initialize chunker model
chunker=Chunker()

#Initialize LLM 
llm=LLMGenerator()

#Sample sentences
documents = documentLoader.load_directory(
    "E:/Skill/LLM & RAG/additional_resources/rag_sample_pdfs"
)

chunks=[]
for doc in documents:
    chunks.extend(chunker.split_text(doc["text"]))
print("chunks : ",len(chunks))
# print(chunks)
#add documents to retriever
retriever.add_documents(chunks)
while True:
    print("###****###")
    query=input("Ask question (type 'exit' to come out)\n")
    if query.lower()=='exit':
        print("Goodbye!")
        break
    results=retriever.retrieve(query,top_k=3)
    # print("results : ", results)
    # Build context
    context = "\n".join(
        result["document"] for result in results
    )

    # Generate answer
    answer = llm.generate(context, query)

    print("\nAnswer:", answer)

    # print("sources:")
    # for index, result in enumerate(results, start=1):
    #     print(f"{index}. {result["document"]}")