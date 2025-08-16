import os
import streamlit as st
from dotenv import load_dotenv
from orchestrator import CatchAIOrchestrator
from datetime import datetime
from typing import List

load_dotenv()

st.set_page_config(page_title="CatchAI • Copiloto Conversacional", page_icon="", layout="wide")

if "orch" not in st.session_state:
    st.session_state.orch = CatchAIOrchestrator(persist_dir="vectorstore")

if "chat" not in st.session_state:
    st.session_state.chat = []  # [{role, content}]

st.title("CatchAI — Copiloto Conversacional sobre Documentos")

with st.sidebar:
    st.header("Subir PDFs")
    uploaded = st.file_uploader(
        "Hasta 5 archivos (PDF)",
        type=["pdf"],
        accept_multiple_files=True,
        help="Arrastra y suelta tus PDFs aquí",
    )
    if uploaded and len(uploaded) > 5:
        st.warning("Solo se permiten hasta 5 PDFs. Se tomarán los primeros 5.")

    col_a, col_b = st.columns(2)
    ingest_clicked = col_a.button("Ingestar", use_container_width=True)
    reset_clicked = col_b.button("Reset VectorStore", type="secondary", use_container_width=True)

    st.markdown("---")
    st.subheader("⚙️ Opcionales")
    sum_clicked = st.button("Resumir", use_container_width=True)
    comp_a = st.text_input("Comparar: nombre archivo A (exacto)")
    comp_b = st.text_input("Comparar: nombre archivo B (exacto)")
    cmp_clicked = st.button("Comparar A vs B", use_container_width=True)
    cls_clicked = st.button("Clasificar por temas", use_container_width=True)

def save_uploads(files) -> List[str]:
    paths = []
    if not files:
        return paths
    os.makedirs("data/uploads", exist_ok=True)
    for i, f in enumerate(files[:5]):
        fname = f.name
        path = os.path.join("data/uploads", fname)
        with open(path, "wb") as out:
            out.write(f.read())
        paths.append(path)
    return paths

if ingest_clicked:
    paths = save_uploads(uploaded)
    if len(paths) == 0:
        st.error("Sube al menos un PDF.")
    else:
        with st.spinner("Procesando e indexando documentos..."):
            stats = st.session_state.orch.ingest_pdfs(paths)
        st.success(f"Listo ✅  Páginas: {stats['pages']} • Chunks: {stats['chunks']}")

if reset_clicked:
    st.session_state.orch.reset_store()
    st.session_state.chat = []
    st.toast("VectorStore reiniciado", icon="♻️")

# Opcionales
if sum_clicked:
    try:
        with st.spinner("Generando resumen ejecutivo..."):
            res = st.session_state.orch.summarize()
        st.subheader("Resumen")
        st.write(res)
    except Exception as e:
        st.error(f"Error: {e}")

if cmp_clicked:
    if not comp_a or not comp_b:
        st.warning("Indica ambos nombres de archivos para comparar (incluye .pdf).")
    else:
        try:
            with st.spinner("Comparando documentos..."):
                cmp_txt = st.session_state.orch.compare(comp_a, comp_b)
            st.subheader("🔍 Comparación")
            st.write(cmp_txt)
        except Exception as e:
            st.error(f"Error: {e}")

if cls_clicked:
    try:
        with st.spinner("Clasificando por temas..."):
            cls_txt = st.session_state.orch.classify()
        st.subheader("🏷️ Clasificación por temas")
        st.write(cls_txt)
    except Exception as e:
        st.error(f"Error: {e}")

# Chat
st.markdown("---")
st.subheader("Conversación")
for m in st.session_state.chat:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

user_q = st.chat_input("Escribe tu pregunta sobre los documentos...")
if user_q:
    st.session_state.chat.append({"role": "user", "content": user_q})
    with st.chat_message("user"):
        st.markdown(user_q)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            try:
                out = st.session_state.orch.answer(user_q, chat_history=st.session_state.chat)
                ans = out["answer"]
                sources = out["sources"]
                st.markdown(ans)
                if sources:
                    st.caption("Fuentes: " + " • ".join(sources))
                st.session_state.chat.append({"role": "assistant", "content": ans + ("\n\n_Fuentes:_ " + ", ".join(sources) if sources else "")})
            except Exception as e:
                st.error(f"Error: {e}")
