from document_loader.loader import DocumentLoader
from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
from chunking.chunker import Chunker
from generator.llm import LLMGenerator
class TerminalInterface:
    def __init__(self):
        self.documentLoader=DocumentLoader()
        self.retriever=Retriever(EmbeddingModel())
        self.llm=LLMGenerator()
        self.chunker=Chunker()

    def display_menu(self):
        options=["Upload documents", "List documents", "Ask questions", "Delete documents","Exit"]
        for index, option in enumerate(options, start=1):
            print(f"{index}. {option}")
    def get_user_choice(self):
        return input("Enter your choice : ")

    def upload_documents(self):
        file_path=input("Enter the folder/file path:")
        documents=self.documentLoader.load(file_path)
        chunks=[]
        for doc in documents: 
            for text in self.chunker.split_text(doc["text"]):
                chunks.append({"source":doc["source"],"text":text})
        self.retriever.add_documents(chunks)

    def ask_question(self):
        query=input("Enter your query: ")
        results=self.retriever.retrieve(query)
        context="\n".join(f"source : {doc["document"]["source"]}: \ntext: \n{doc["document"]["text"]}" for doc in results)
        answer=self.llm.generate(context,query)
        return answer
        

    def run(self):
        while True:
            self.display_menu()
            choice=self.get_user_choice()
            if choice=="1":
                self.upload_documents()
            elif choice=="2":
                pass
            elif choice=="3":
                print(self.ask_question())
            elif choice=="4":
                pass
            elif choice=="5":
                pass
            else:
                print("Error:  Select available options")