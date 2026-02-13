import os
from sentence_transformers import SentenceTransformer
from llama_cpp import Llama

# 전역 변수로 모델을 관리 (메모리 절약)
_emb_model = None
_llm_model = None


def get_emb_model():
    global _emb_model
    if _emb_model is None:
        print("📥 임베딩 모델 로딩 중...")
        _emb_model = SentenceTransformer("intfloat/multilingual-e5-base")
    return _emb_model


def get_llm_model():
    global _llm_model
    if _llm_model is None:
        # 1. 모델 파일 경로 설정 (backend/models 폴더 안)
        # 현재 파일 위치: backend/app/services/llm_engine.py
        # 목표 파일 위치: backend/models/gemma-3-12b-it-q4_k_m.gguf

        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # backend/
        model_dir = os.path.join(base_dir, "models")
        model_path = os.path.join(model_dir, "gemma-3-12b-it-q4_k_m.gguf")

        # 2. 파일 존재 확인
        if not os.path.exists(model_path):
            print(f"⚠️ 모델 파일을 찾을 수 없습니다: {model_path}")
            # 테스트를 위해 에러를 내지 않고 None 반환 (실제 운영시는 에러 내야 함)
            return None

        print(f"📥 LLM 모델 로딩 중... ({model_path})")

        # 3. Llama 모델 로드
        _llm_model = Llama(
            model_path=model_path,
            n_ctx=4096,  # 컨텍스트 길이 (너무 크면 메모리 부족)
            n_gpu_layers=-1,  # GPU 사용 (없으면 0)
            verbose=False
        )
    return _llm_model