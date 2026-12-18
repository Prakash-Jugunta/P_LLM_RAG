from pathlib import Path
from pypdf import PdfReader

class DocumentLoader:
    def __init__(self):
        pass
    def load(self,file_path):
        file_path=Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        #If the path leads to a directory
        if file_path.is_dir():
            return self.load_directory(file_path)
        extension=file_path.suffix
        if extension==".pdf":
            return self.load_pdf(file_path)
        elif extension==".txt":
            return self.load_txt(file_path)
        else:
            raise ValueError(f"Unsupported file type: {extension}")
    def load_pdf(self,file_path):
        reader=PdfReader(file_path)
        extracted_text=[]
        for page in reader.pages:
            text=page.extract_text()
            if text:
                extracted_text.append(text)
        # return "\n".join(extracted_text)
        return [{"source":file_path.name, "text":"\n".join(extracted_text)}]
    
    def load_txt(self,file_path):
        # return file_path.read_text(encoding="utf-8")
        return [{"source":file_path.name, "text":file_path.read_text(encoding="utf-8")}]
    def load_directory(self, directory_path):
        # directory=Path(directory_path)
        directory=directory_path
        if not directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")
        documents=[]
        for file_path in directory.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in [".pdf",".txt"]:
                text=self.load(file_path)[0]["text"]
                documents.append({
                    "source":file_path.name,
                    "text":text
                })
        print("\nDocuments loaded:")

        for doc in documents:
            print(f"File: {doc['source']}")
            print(f"Characters: {len(doc['text'])}")
            print("-" * 40)
        return documents
        
            