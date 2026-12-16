# Architecture Diagram

![RAG Architecture](./additional_resources/image.png)

# LLM & RAG

A Python-based Retrieval-Augmented Generation (RAG) project using FAISS and Google Gemini. It retrieves relevant information from documents and generates context-aware answers.

## 1. Environment Setup

**Requirements:** Python 3.12 (required)

Clone the repository:

```bash
git clone <repository-url>
cd LLM-RAG
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_api_key
```

**Security notes:**
- Never commit `.env` files or API keys.
- Double-check `.gitignore` to prevent accidental exposure of secrets.
- Never commit virtual environments or cache files.

Run the application:

```bash
python main.py
```

## 2. Project Structure

```text
LLM-RAG/
├── additional_resources/
│   ├── image.png
│   └── rag_sample_pdfs/
│       ├── 01_machine_learning_basics.pdf
│       ├── 02_rag_and_embeddings.pdf
│       └── 03_python_and_apis.pdf
├── embeddings/
│   └── embedding_model.py
├── chunking/
│   └── chunker.py
├── retriever/
│   └── retriever.py
├── vector_store/
│   └── vector_store.py
├── generator/
│   └── llm.py
├── document_loader/
│   └── loader.py
├── tests/
│   ├── test_chunker.py
│   └── test_loader.py
├── main.py
├── requirements.txt
├── .env
└── .gitignore
```

## 3. Implemented Modules

- **Document Loader:** Loads and extracts text from PDF and TXT files. Supports loading multiple documents from a directory.
- **Embeddings:** Converts text into numerical vectors using an embedding model.
- **Chunking:** Splits documents into smaller chunks for efficient retrieval.
- **Retriever:** Retrieves relevant document chunks based on query similarity.
- **Vector Store:** Uses FAISS for vector storage and similarity search.
- **LLM Generator:** Uses the Google Gemini API to generate context-aware answers.
- **Dynamic Querying:** Accepts multiple questions through the command line.

## 4. Commit Convention

Use these commit message prefixes:

| Prefix | Purpose |
|---|---|
| `started:` | Project initialization |
| `module:` | Adding a new module |
| `update:` | Updating existing functionality |
| `fix:` | Bug fixes |
| `test:` | Adding or updating tests |
| `docs:` | Documentation changes |
| `feat:` | Adding a new feature |

Examples from the project:

```text
started: project initialization
module: embedding layer added
module: retriever layer added
module: chunker module added
update: updated retriever with vector store
module: LLM module added
update: can take questions from CMD
feat: add PDF and TXT document loader
```

## 5. Pending Tasks

- [x] PDF document ingestion
- [x] TXT document ingestion
- [ ] Source attribution and metadata preservation
- [ ] Similarity score threshold
- [ ] Hybrid search
- [ ] Re-ranking
- [ ] Conversation history
- [ ] Streamlit interface
- [ ] Retrieval and answer evaluation
- [ ] Dockerization
- [ ] GitHub Actions (CI/CD)

## 6. Contribution Guidelines

**All contributors must follow this workflow.**

1. Do not directly modify or push changes to `main`.
2. Create a separate branch for every task.
3. Implement and test changes locally.
4. Commit and push changes to your branch.
5. Open a Pull Request (PR) targeting `main`.
6. Wait for review and approval.
7. Only reviewed and approved PRs may be merged into `main`.

### Branch Naming

```text
feature/pdf-ingestion
feature/metadata-preservation
feature/hybrid-search
feature/streamlit-ui
fix/retriever-bug
```

**The `main` branch is protected. No direct commits or unreviewed merges are allowed.**

## 7. Important Notes

- Always work on a separate feature branch.
- Keep API keys and secrets out of version control.
- Update `requirements.txt` whenever dependencies change.
- Test changes before opening a PR.
- Keep commits small and descriptive.
- Do not commit virtual environments, cache files, or unnecessary generated artifacts.
- Ensure sample documents do not contain confidential information.
