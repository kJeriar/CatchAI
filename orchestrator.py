import os
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# LangChain (paquetes "nuevos")
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Loaders
from langchain_community.document_loaders import PyPDFLoader

# Proveedores LLM/Embeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_community.chat_models import ChatOllama
from langchain_community.embeddings import OllamaEmbeddings

load_dotenv()


def build_llm_and_embeddings():

    provider = os.getenv("PROVIDER", "OPENAI").upper()
    if provider == "OLLAMA":
        base = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
        chat_model = os.getenv("OLLAMA_CHAT_MODEL", "llama3.1:8b")
        embed_model = os.getenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large")
        llm = ChatOllama(model=chat_model, base_url=base, temperature=0)
        embeddings = OllamaEmbeddings(model=embed_model, base_url=base)
        return llm, embeddings, provider, embed_model
    else:
        chat_model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        embed_model = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
        llm = ChatOpenAI(model=chat_model, temperature=0)
        embeddings = OpenAIEmbeddings(model=embed_model)
        return llm, embeddings, provider, embed_model


class CatchAIOrchestrator:

    def __init__(self, persist_dir: str = "vectorstore", system_prompt_path: str = "prompts/system_prompt.txt"):
        # Modelos / proveedor
        self.llm, self.embeddings, self.provider, self.embed_model_name = build_llm_and_embeddings()

        # Aislar colección y carpeta por modelo de embeddings (evita choque de dimensiones)
        safe_embed_name = self.embed_model_name.replace(":", "_").replace("-", "_")
        self.collection_name = f"catchai_{safe_embed_name}"

        # Persistencia: subcarpeta por colección
        self.base_persist_dir = persist_dir
        self.persist_dir = os.path.join(self.base_persist_dir, self.collection_name)
        os.makedirs(self.persist_dir, exist_ok=True)

        self.vs: Optional[Chroma] = None
        self.retriever = None

        with open(system_prompt_path, "r", encoding="utf-8") as f:
            self.system_prompt = f.read().strip()

    # -------------- INGESTA --------------
    def ingest_pdfs(self, pdf_paths: List[str]) -> Dict[str, Any]:
      
        all_docs: List[Document] = []
        for p in pdf_paths:
            loader = PyPDFLoader(p)
            docs = loader.load()
            for d in docs:
                d.metadata["source"] = os.path.basename(p)
            all_docs.extend(docs)

        splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
        chunked = splitter.split_documents(all_docs)

        if self.vs is None:
            self.vs = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
                persist_directory=self.persist_dir,  # Chroma ≥ 0.5 persiste automáticamente
            )

        self.vs.add_documents(chunked)

        # Retriever MMR: diversidad de evidencias
        self.retriever = self.vs.as_retriever(
            search_type="mmr",
            search_kwargs={"k": 4, "fetch_k": 16, "lambda_mult": 0.5},
        )

        return {"pages": len(all_docs), "chunks": len(chunked)}

    # -------------- QA --------------
    def answer(self, query: str, chat_history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        
        if self.retriever is None:
            if self.vs is None:
                raise RuntimeError("No hay documentos cargados. Sube PDFs e ingesta antes de preguntar.")
            self.retriever = self.vs.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 4, "fetch_k": 16, "lambda_mult": 0.5},
            )

        docs = self.retriever.get_relevant_documents(query)
        if not docs:
            return {
                "answer": "No encontré evidencia suficiente en los documentos para responder esa pregunta.",
                "sources": [],
            }

        context = "\n\n".join(
            [f"[{i+1}] ({d.metadata.get('source','?')}) {d.page_content[:800]}" for i, d in enumerate(docs)]
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt + "\n\nContexto:\n{context}"),
            ("human", "Pregunta: {question}\n\nResponde en español de Chile cuando sea apropiado.")
        ])

        chain = prompt | self.llm | StrOutputParser()
        try:
            answer_text = chain.invoke({"context": context, "question": query})
        except Exception as e:
            msg = str(e)
            if "insufficient_quota" in msg or "RateLimitError" in msg:
                raise RuntimeError("No hay cupo del proveedor. Revisa Billing/Usage o usa PROVIDER=OLLAMA.")
            raise

        sources: List[str] = []
        for d in docs:
            src = d.metadata.get("source", "?")
            if src not in sources:
                sources.append(src)

        return {"answer": answer_text.strip(), "sources": sources}

    # -------------- RESUMEN --------------
    def _summarize_text(self, text: str, title: str = "") -> str:
   
        sp = (
            "Eres un asistente que redacta resúmenes ejecutivos claros y accionables. "
            "Resume en 5–8 viñetas con títulos breves. Cierra con 'Riesgos y Vacíos'."
        )
        prompt = ChatPromptTemplate.from_messages([
            ("system", sp),
            ("human", "Título: {title}\n\nTexto:\n{content}")
        ])
        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({"title": title, "content": text[:12000]})  # 12KB máx

    def compare(self, file_a: str, file_b: str, prompt_path: str = "prompts/compare_prompt.txt") -> str:
        
        if self.vs is None:
            raise RuntimeError("No hay documentos cargados.")

        a_text_full = self._concat_by_source(file_a)
        b_text_full = self._concat_by_source(file_b)

        # Validaciones
        if not a_text_full or not b_text_full:
            missing = []
            if not a_text_full: missing.append(f"A: {file_a}")
            if not b_text_full: missing.append(f"B: {file_b}")
            return "No encontré contenido para " + " y ".join(missing) + ". Verifica los nombres (incluye .pdf) y que se hayan ingerido."

        # Si son prácticamente iguales, cortar rápido
        def norm(s: str) -> str:
            return "".join(s.lower().split())
        if norm(a_text_full) == norm(b_text_full):
            return f"Los documentos **{file_a}** y **{file_b}** parecen **idénticos** (mismo contenido tras normalización)."

        # 1) Resumimos cada uno (mucho más liviano para el LLM local)
        a_sum = self._summarize_text(a_text_full, title=file_a)
        b_sum = self._summarize_text(b_text_full, title=file_b)

        # 2) Comparamos resúmenes con el prompt de comparación
        with open(prompt_path, "r", encoding="utf-8") as f:
            cp = f.read().strip()

        prompt = ChatPromptTemplate.from_messages([
            ("system", cp),
            ("human", "Resumen A ({file_a}):\n{a}\n\nResumen B ({file_b}):\n{b}\n\nEntrega el análisis solicitado (similitudes, diferencias, conflictos y recomendaciones).")
        ])
        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({"file_a": file_a, "file_b": file_b, "a": a_sum, "b": b_sum})


    # -------------- CLASIFICACIÓN --------------
    def classify(self, prompt_path: str = "prompts/classify_prompt.txt") -> str:

        if self.vs is None:
            raise RuntimeError("No hay documentos cargados.")

        with open(prompt_path, "r", encoding="utf-8") as f:
            clp = f.read().strip()

        texts, meta = self._get_all_texts_and_meta()
        sample_pairs = list(zip(meta, texts))[:60]
        content = "\n".join([f"({m.get('source','?')}) {t}" for m, t in sample_pairs])[:40000]

        prompt = ChatPromptTemplate.from_messages([
            ("system", clp),
            ("human", "Contenido para analizar:\n{content}")
        ])
        chain = prompt | self.llm | StrOutputParser()
        return chain.invoke({"content": content})

    # -------------- UTILIDADES --------------
    def reset_store(self):

        if os.path.isdir(self.persist_dir):
            for p in os.listdir(self.persist_dir):
                full = os.path.join(self.persist_dir, p)
                if os.path.isdir(full):
                    import shutil
                    shutil.rmtree(full, ignore_errors=True)
                else:
                    os.remove(full)
        self.vs = None
        self.retriever = None

    # -------------- HELPERS INTERNOS --------------
    def _get_all_texts_and_meta(self):
        
        if not hasattr(self.vs, "_collection"):
            raise RuntimeError("No se pudo acceder a la colección interna de Chroma.")
        results = self.vs._collection.get(include=["metadatas", "documents"])
        return results.get("documents", []), results.get("metadatas", [])

    def _concat_by_source(self, src: str) -> str:
        
        texts, metas = self._get_all_texts_and_meta()
        parts = [t for t, m in zip(texts, metas) if m.get("source") == src]
        return "\n".join(parts)
