"""Minimal Streamlit client for registering/logging in, uploading documents, and querying."""

import os

import httpx
import streamlit as st

API_URL = os.getenv("RAG_API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="Document Intelligence Platform", layout="wide")
st.title("Document Intelligence Platform")

if "token" not in st.session_state:
    st.session_state.token = ""

with st.sidebar:
    st.header("Authentication")
    mode = st.radio("Action", ["Login", "Register"], horizontal=True)
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    tenant_name = st.text_input("Tenant Name", value="default-org") if mode == "Register" else ""

    if st.button("Submit"):
        endpoint = "/auth/register" if mode == "Register" else "/auth/login"
        payload = (
            {"tenant_name": tenant_name, "email": email, "password": password}
            if mode == "Register"
            else {"email": email, "password": password}
        )
        resp = httpx.post(f"{API_URL}{endpoint}", json=payload, timeout=15.0)
        if resp.status_code in (200, 201):
            st.session_state.token = resp.json()["access_token"]
            st.success("Authenticated!")
        else:
            st.error(resp.text)

if not st.session_state.token:
    st.info("Log in or register in the sidebar to upload documents and ask questions.")
    st.stop()

headers = {"Authorization": f"Bearer {st.session_state.token}"}

col_upload, col_query = st.columns([1, 2])

with col_upload:
    st.subheader("Upload Document")
    uploaded = st.file_uploader("Choose PDF, DOCX, TXT, or MD", type=["pdf", "docx", "txt", "md"])
    visibility = st.selectbox("Visibility", ["private", "tenant"])
    if uploaded and st.button("Upload & Index"):
        files = {"file": (uploaded.name, uploaded.getvalue())}
        resp = httpx.post(
            f"{API_URL}/documents",
            headers=headers,
            files=files,
            data={"visibility": visibility},
            timeout=60.0,
        )
        if resp.status_code == 201:
            st.success(f"Indexed: {resp.json()['filename']} ({resp.json()['chunk_count']} chunks)")
        else:
            st.error(resp.text)

    st.subheader("Your Documents")
    docs_resp = httpx.get(f"{API_URL}/documents", headers=headers, timeout=15.0)
    if docs_resp.status_code == 200:
        for doc in docs_resp.json()["items"]:
            st.write(f"- **{doc['filename']}** ({doc['status']}, {doc['chunk_count']} chunks)")

with col_query:
    st.subheader("Ask a Question")
    question = st.text_input("Question")
    retrieval_mode = st.selectbox("Retrieval Mode", ["hybrid", "dense", "keyword"])
    top_k = st.slider("Top-K", 1, 10, 5)
    if st.button("Ask") and question:
        resp = httpx.post(
            f"{API_URL}/query",
            headers=headers,
            json={"question": question, "retrieval_mode": retrieval_mode, "top_k": top_k},
            timeout=30.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data["abstained"]:
                st.warning(f"Abstained: {data['reason']}")
            else:
                st.markdown(f"**Answer:** {data['answer']}")
            st.caption(f"Latency: {data['latency_ms']} ms | Model: {data['model']}")
            if data["citations"]:
                st.markdown("**Citations:**")
                for c in data["citations"]:
                    st.write(
                        f"- Chunk {c['chunk_id']} (Doc {c['document_id'][:8]}, Page {c['page']})"
                    )
        else:
            st.error(resp.text)
