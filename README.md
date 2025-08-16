CatchAI – Copiloto Conversacional sobre Documentos
Objetivo: permitir subir hasta 5 PDFs y hacer preguntas en lenguaje natural sobre su contenido, con respuestas contextuales y una orquestación clara. Incluye funciones opcionales de resumen, comparación entre documentos y clasificación por temas.
**************
Contenidos
**************
Arquitectura
Flujo conversacional
Requisitos previos
Configuración de variables (.env)
Instalación y ejecución
Uso
Persistencia e índices por modelo de embeddings
Justificación de elecciones técnicas
Limitaciones actuales
Roadmap
Solución de problemas
Estructura del proyecto
Licencia
**************
Arquitectura
**************
Interfaz: Streamlit (app.py) con chat y barra lateral para ingesta de PDFs y acciones.
Orquestación: CatchAIOrchestrator (orchestrator.py), que implementa:
Ingesta PDF → extracción → división en chunks.
Vectorización de chunks con embeddings.
Almacenamiento en Chroma (persistencia local).
Recuperación por MMR y construcción de contexto.
LLM para respuesta contextual.
Extras: resumen, comparación, clasificación.
Vector store: Chroma 0.5+ con persistencia por carpeta.
Modelos: soporte dual
Local: Ollama (modelos de chat y embeddings en el host).
Nube: OpenAI (si se configura PROVIDER=OPENAI).
**************
Diagrama :
**************
Usuario → Streamlit (app.py) → Orchestrator (RAG)  Ingesta PDFs ──────────────→ Loader/Chunker → Embeddings → Chroma (persist)  Pregunta ──────────────────→ Retriever (MMR) → Prompt Contextual → LLM → Respuesta + fuentes                               └──────────────→ Resumir / Comparar / Clasificar
**************
Flujo conversacional
**************
Subida de 1–5 PDFs (barra lateral).
Extracción de texto y división en chunks (por defecto 900/120).
Vectorización y almacenamiento en Chroma.
Recuperación por MMR y armado de contexto.
Respuesta del LLM con listado de fuentes (archivos involucrados).
Funciones opcionales:
Resumen: consolidación y resumen ejecutivo.
Comparación: comparación crítica entre dos documentos. Implementación optimizada que compara resúmenes para reducir tokens y latencia en modelos locales.
Clasificación: identificación de temas y tabla de puntos clave.
**************
Requisitos previos
**************
Docker Desktop (incluye Docker Compose).
macOS, Linux o Windows.
Para uso local sin costos:
Ollama instalado en el host y modelos descargados.
Instalación de Ollama (macOS con Homebrew):
brew install --cask ollamaopen -a Ollamaollama pull llama3.2:3bollama pull mxbai-embed-large
Verificación:
ollama listcurl http://localhost:11434/api/embeddings -d '{"model":"mxbai-embed-large","prompt":"hola"}'
**************
Configuración de variables (.env)
**************
El proyecto soporta dos proveedores. Recomendado para cero costo: Ollama.
Plantilla recomendada para Ollama:
# Proveedor local (Ollama)PROVIDER=OLLAMAOLLAMA_BASE_URL=http://host.docker.internal:11434OLLAMA_CHAT_MODEL=llama3.2:3bOLLAMA_EMBED_MODEL=mxbai-embed-large
Alternativa OpenAI:
# Proveedor en la nube (OpenAI)PROVIDER=OPENAIOPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxOPENAI_CHAT_MODEL=gpt-4o-miniOPENAI_EMBED_MODEL=text-embedding-3-small

**************
Instalación y ejecución
copiar y descomprimir el proyecto y entra a la carpeta raíz.
Con Docker:
cp .env  
**********crear el archivo .env con las caracteristicas señaladas en la parte superior ********      
********
docker compose up --build
************
abrir el servidor local
**************
disponible en http://localhost:8501
**************
Parar y liberar recursos:
Ctrl + Cdocker compose down


******************************
Uso
******************************
Abrir http://localhost:8501.
Subir hasta 5 PDFs desde la barra lateral.
Pulsar Ingestar. Se mostrará un mensaje con páginas y chunks.
Escribir preguntas en el chat.
Opcionales:
Resumir: genera un resumen ejecutivo.
Comparar A vs B: proporcionar nombres de archivos exactos (incluye .pdf).
Clasificar por temas.
Rutas de datos:
Archivos: ./data/uploads/
Índices: ./vectorstore/<colección_por_modelo>/
******************************
Persistencia e índices por modelo de embeddings
******************************
Para evitar conflictos de dimensiones al cambiar de modelo de embeddings, la colección y la carpeta de persistencia se nombran usando el modelo de embeddings. Ejemplos típicos de dimensiones:
mxbai-embed-large: 1024
nomic-embed-text: 768
all-minilm: 384
Si se cambia de modelo de embeddings:
docker compose downrm -rf vectorstore/docker compose up
Esto asegura que no se mezclen embeddings de distinta dimensionalidad en la misma colección.

Justificación de elecciones técnicas
******************************
Streamlit: rapidez para prototipar una interfaz conversacional con estado sencillo.
LangChain + Chroma: ecosistema maduro para RAG local; Chroma 0.5+ simplifica persistencia.
******************************
Soporte dual de modelos:
******************************
Ollama: ejecución local sin costos ni dependencias externas.
OpenAI: alternativa de alta calidad si se cuenta con cuota.(desarrollada, pero no usada)
Recuperación MMR: mejora diversidad de pasajes y reduce redundancia.
Comparación basada en resúmenes: reduce tokens y latencia en entornos locales.
******************************
Alternativas:
******************************
Vector stores: Qdrant/Weaviate si se requiere rendimiento distribuido o escalado horizontal.
Frameworks: LlamaIndex para flujos declarativos; CrewAI para multiagente.
Modelos locales: otras variantes en Ollama según hardware.
******************************
Limitaciones actuales
******************************
PDFs escaneados sin OCR no extraen texto.
Citado por archivo (no por número de página).
Evaluación automatizada limitada (no se incluye un harness de pruebas Q/A).
Rendimiento de LLM local depende del hardware (CPU/GPU y tamaño del modelo).
******************************
Roadmap
******************************
OCR para PDFs escaneados (pytesseract).
Citas por página y enlaces a ubicación exacta.
Reranking con cross-encoder.
Memoria conversacional explícita y seguimiento de turnos.
Banco de pruebas y métricas de evaluación para RAG.
API FastAPI completa con autenticación y almacenamiento en S3/GCS.
Selector en UI para cambiar proveedor y modelos sin reiniciar.
******************************
******************************
Solución de problemas
******************************

Abre Docker Desktop y reinicia la terminal. Verifica con:
docker --versiondocker compose version
Faltan paquetes de LangChain
******************************
Asegúrate de que requirements.txt incluya:
langchain-communitylangchain-text-splitterslangchain-chroma
******************************
Reconstruye la imagen:
******************************
docker compose down
docker compose build --no-cachedocker 
compose up
******************************
Descarga el modelo en el host Ollama:
ollama pull llama3.2:3bollama pull mxbai-embed-large
******************************
InvalidDimensionException (Chroma)
Cambiaste de modelo de embeddings. Limpia y reingesta:
docker compose downrm -rf vectorstore/docker compose up
******************************
RateLimitError / insufficient_quota (OpenAI)
Revisa Billing/Usage en OpenAI o cambia a PROVIDER=OLLAMA.
******************************
Comparación lenta o bloqueada
Usa llama3.2:3b para chat en Ollama.
La implementación de comparación usa resúmenes para reducir tokens. Si sigue lento, reduce tamaños en orchestrator.py.
******************************
La app muestra 0.0.0.0
Accede desde el host como http://localhost:8501.
******************************
Estructura del proyecto***************
******************************
CatchAI/
├── app.py
├── api.py
├── orchestrator.py
├── prompts/
│   ├── system_prompt.txt
│   ├── summarize_prompt.txt
│   ├── compare_prompt.txt
│   └── classify_prompt.txt
├── data/
│   └── uploads/
├── vectorstore/
│   └── catchai_<modelo_embeddings>/
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── .env.example
└── README.md

