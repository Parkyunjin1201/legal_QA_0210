import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional

from backend.app.services.es_client import get_es_client
from backend.app.services.indexer import index_documents
from backend.app.services.rag_service import run_rag_pipeline

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionRequest(BaseModel):
    url: str


class ChatRequest(BaseModel):
    query: str
    es_url: str
    index_name: str

@app.post("/api/connect")
def connect_db(req: ConnectionRequest):
    es = get_es_client(req.url)
    if es and es.ping():
        return {"status": "success", "message": f"Elasticsearch 연결 성공! ({req.url})"}
    else:
        raise HTTPException(status_code=400, detail="Elasticsearch에 연결할 수 없습니다.")

@app.post("/api/index")
def run_indexing():
    es_url = "http://localhost:9200"
    index_name = "legal_data"

    es = get_es_client(es_url)
    if not es:
        raise HTTPException(status_code=500, detail="DB 연결 실패")

    current_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(current_dir)
    data_dir = os.path.join(root_dir, "data")

    try:
        success_count, msg = index_documents(es, index_name, data_dir=data_dir)
        if success_count > 0:
            return {"status": "success", "count": success_count, "message": msg}
        else:
            return {"status": "warning", "count": 0, "message": msg}
    except Exception as e:
        print(f"Index Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat")
def chat(req: ChatRequest):
    es = get_es_client(req.es_url)
    if not es:
        raise HTTPException(status_code=500, detail="DB 연결 실패")

    try:
        result = run_rag_pipeline(es, req.index_name, req.query)
        return result

    except Exception as e:
        print(f"RAG Error: {e}")
        return {
            "answer": "죄송합니다. 답변을 생성하는 도중 오류가 발생했습니다.",
            "logs": [f"Error 발생: {str(e)}"],
            "evidence": []
        }