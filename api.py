from fastapi import FastAPI
from pydantic import BaseModel
from orchestrator import CatchAIOrchestrator

app = FastAPI(title="CatchAI API")
orch = CatchAIOrchestrator(persist_dir="vectorstore")

class AskBody(BaseModel):
    question: str

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/ask")
def ask(b: AskBody):
    out = orch.answer(b.question)
    return out
