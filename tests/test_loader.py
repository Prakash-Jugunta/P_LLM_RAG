# from document_loader.loader import DocumentLoader

# documentLoader=DocumentLoader()
# text=documentLoader.load("additional_resources/2027 IEDP JD FTE.pdf")
# print(text)

from pathlib import Path
file_path=input("enter path: ")
print(file_path)
reader=Path(file_path)
for read in reader.iterdir():
    print(read)