# Architecture Diagram
![alt text](./additional_resources/image.png)


# LLM & RAG

A Python-based Retrieval-Augmented Generation (RAG) project using FAISS
and Google Gemini. It retrieves relevant information from documents and
generates context-aware answers.

## 1. Environment Setup

**Requirements:** Python 3.12 (MUST)

``` bash
git clone <repository-url>
cd LLM-RAG
python -m venv .venv
```

Activate on Windows:

``` powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

``` bash
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root:

``` env
GEMINI_API_KEY=your_api_key
```

Never commit `.env` or API keys. 

Double check your .gitignore for any data secret key leaks.

Run the application:

``` bash
python main.py
```

## 2. Project Structure

``` text
LLM-RAG/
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
├── tests/
│   └── test_chunker.py
├── main.py
├── requirements.txt
├── .env
└── .gitignore
```

## 3. Implemented Modules

-   **Embeddings:** Converts text into numerical vectors.
-   **Chunking:** Splits documents into smaller chunks.
-   **Retriever:** Retrieves relevant document chunks.
-   **Vector Store:** Uses FAISS for vector storage and similarity
    search.
-   **LLM Generator:** Uses the Gemini API to generate answers.
-   **Dynamic Querying:** Accepts multiple questions through the command
    line.

## 4. Commit Convention

Use these commit message prefixes:

  Prefix       Purpose
  ------------ ---------------------------------
  `started:`   Project initialization
  `module:`    Adding a new module
  `update:`    Updating existing functionality
  `fix:`       Bug fixes
  `test:`      Adding or updating tests
  `docs:`      Documentation changes

Examples from the project history:

``` text
started: project initialization
module: embedding layer added
module: retriever layer added
module: chunker module added
update: updated retriever with vector store
module: LLM module added
update: can take questions from CMD
```

## 5. Pending Tasks

-   [ ] PDF document ingestion
-   [ ] TXT document ingestion
-   [ ] Source attribution
-   [ ] Similarity score threshold
-   [ ] Hybrid search
-   [ ] Re-ranking
-   [ ] Conversation history
-   [ ] Streamlit interface
-   [ ] Retrieval and answer evaluation
-   [ ] Dockerization
-   [ ] GitHub Actions (CI/CD)

## 6. Contribution Guidelines

**All contributors must follow this workflow.**

1.  Do not directly modify or push changes to `main`.
2.  Create a separate branch for every task.
3.  Implement and test changes locally.
4.  Commit and push changes to your branch.
5.  Open a Pull Request (PR) targeting `main`.
6.  Wait for review and approval.
7.  Only reviewed and approved PRs may be merged into `main`.

### Branch Naming

``` text
feature/pdf-ingestion
feature/hybrid-search
feature/streamlit-ui
fix/retriever-bug
```

**The `main` branch is protected. No direct commits or unreviewed merges
are allowed.**

## 7. Important Notes

-   Always work on your own branch.
-   Keep API keys and secrets out of version control.
-   Update `requirements.txt` when dependencies change.
-   Test changes before opening a PR.
-   Keep commits small and descriptive.
-   Do not commit virtual environments, cache files, or generated
    artifacts.
