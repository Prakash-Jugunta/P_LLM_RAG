from document_loader.loader import DocumentLoader

documentLoader=DocumentLoader()
text=documentLoader.load("additional_resources/2027 IEDP JD FTE.pdf")
print(text)