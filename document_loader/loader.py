from pathlib import Path
from pypdf import PdfReader

class DocumentLoader:
    def __init__(self):
        pass
    def load(self,file_path):
        file_path=Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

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
        return "\n".join(extracted_text)
    
    def load_txt(self,file_path):
        return file_path.read_text(encoding="utf-8")