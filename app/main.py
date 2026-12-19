from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.agent import answer_question
from app.config import settings
from app.rag.ingest import ingest, ingest_file
from app.schemas import ChatRequest, ChatResponse

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {
        "code": 200,
        "message": "success",
        "data": {
            "app": settings.app_name,
            "llm_enabled": bool(settings.llm_api_key),
            "embedding_mode": "remote" if settings.embedding_api_key else "local-hashing",
            "java_api_base": settings.java_api_base,
        },
    }


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    return await answer_question(request)


@app.post("/api/knowledge/rebuild")
async def rebuild_knowledge():
    result = ingest(rebuild=True)
    return {"code": 200, "message": "知识库重建完成", "data": result}


@app.post("/api/knowledge/upload")
async def upload_knowledge(file: UploadFile = File(...)):
    content = await file.read()
    result = ingest_file(file.filename, content)
    return {"code": 200, "message": "文档上传并写入成功", "data": result}


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
