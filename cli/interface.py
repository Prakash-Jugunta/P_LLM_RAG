from document_loader.loader import DocumentLoader
from embeddings.embedding_model import EmbeddingModel
from retriever.retriever import Retriever
from generator.llm import LLMGenerator
class TerminalInterface:
    def __init__(self):
        self.documentLoader=DocumentLoader()
        self.retriever=Retriever(EmbeddingModel())
        self.llm=LLMGenerator()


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
            chunks.append(doc["text"])
        self.retriever.add_documents(chunks)

    def ask_question(self):
        query=input("Enter your query: ")
        results=self.retriever.retrieve(query)
        context = "\n".join(
        result["document"] for result in results)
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