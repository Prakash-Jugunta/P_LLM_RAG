from chunking.chunker import Chunker

# Initialize chunker
chunker = Chunker(chunk_size=5, chunk_overlap=2)

# Sample document
text = """
RAG combines retrieval with language models.
Embeddings convert text into numerical vectors.
Retrieval finds relevant information from documents.
"""

# Split document into chunks
chunks = chunker.split_text(text)

# Display results
print("Original document:")
print(text)

print("\nGenerated chunks:")

for index, chunk in enumerate(chunks, start=1):
    print(f"Chunk {index}: {chunk}")

print("\nTotal chunks:", len(chunks))
