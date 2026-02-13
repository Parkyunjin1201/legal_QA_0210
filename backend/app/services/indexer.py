import os
import re
from elasticsearch import helpers
from sentence_transformers import SentenceTransformer

# 임베딩 모델 로드 (최초 실행 시 다운로드됨)
model = SentenceTransformer("intfloat/multilingual-e5-base")


# 1. 노이즈 제거
def clean_text_noise(text):
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        l = line.strip()
        if re.match(r"^-\s*\d+\s*-$", l): continue
        if "개인정보유출주의" in l or "등록자:" in l or "출력자:" in l: continue
        if "2025가단" in l and "제출" in l: continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


# 2. 문서 타입 판단
def identify_doc_type(file_name):
    if any(x in file_name for x in ["판결문", "선고", "판결"]):
        return "판결문"
    elif any(x in file_name for x in ["준비서면", "의견서", "소장", "답변서", "신청서"]):
        return "준비서면"
    return "기타"


# 3. 판결문 청킹 (헤더 기준)
def chunk_judgment(text):
    headers = ["주문", "청구취지", "이유", "판결선고", "결론"]
    return _core_chunking(text, headers)


# 4. 준비서면 청킹 (서면 헤더 기준)
def chunk_brief(text):
    headers = ["청구취지", "청구원인", "답변", "반박", "주장", "결론", "입증방법", "다음"]
    return _core_chunking(text, headers)


# 공통 청킹 로직
def _core_chunking(text, headers):
    idx_patterns = [r"^\d+\.", r"^[가나다라마바사]\.", r"^\d+\)", r"^\(\d+\)", r"^[①-⑮]"]
    chunks = []
    current_section = "서두"
    buffer = []

    clean_txt = clean_text_noise(text)

    for line in clean_txt.split('\n'):
        clean_line = line.strip()
        if not clean_line: continue

        is_header = False
        # 헤더 감지
        if clean_line.replace(" ", "") in headers:
            is_header = True
            new_section = clean_line.replace(" ", "")

        # 번호 패턴 감지
        if not is_header:
            for pat in idx_patterns:
                if re.match(pat, clean_line) and len(clean_line) < 40:
                    is_header = True
                    new_section = clean_line
                    break

        if is_header:
            if buffer:
                chunks.append({"section": current_section, "text": "\n".join(buffer)})
                buffer = []
            current_section = new_section
        else:
            buffer.append(clean_line)
            # 너무 길어지면 자르기
            if len("\n".join(buffer)) > 700:
                chunks.append({"section": current_section, "text": "\n".join(buffer)})
                buffer = []

    if buffer:
        chunks.append({"section": current_section, "text": "\n".join(buffer)})
    return chunks


# 5. ES 인덱스 생성 및 데이터 적재 (메인 함수)
def index_documents(es, index_name, data_dir="data"):
    # 1) 인덱스 생성 (매핑 정의)
    if not es.indices.exists(index=index_name):
        mapping = {
            "mappings": {
                "properties": {
                    "file_name": {"type": "keyword"},
                    "section_title": {"type": "text"},
                    "para_text": {"type": "text"},
                    "doc_type": {"type": "keyword"},
                    "para_vector": {
                        "type": "dense_vector",
                        "dims": 768,
                        "index": True,
                        "similarity": "cosine"
                    }
                }
            }
        }
        es.indices.create(index=index_name, body=mapping)
        print(f"✅ 인덱스 생성 완료: {index_name}")

    # 2) 파일 읽기 및 벡터화
    actions = []
    files = [f for f in os.listdir(data_dir) if f.endswith('.txt')]  # txt 파일만 처리 (PDF는 변환 필요)

    if not files:
        return 0, "data 폴더에 처리할 .txt 파일이 없습니다."

    print(f"📂 발견된 파일: {len(files)}개")

    for file_name in files:
        file_path = os.path.join(data_dir, file_name)
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        doc_type = identify_doc_type(file_name)

        # 타입에 따른 청킹
        if doc_type == "판결문":
            chunks = chunk_judgment(content)
        else:
            chunks = chunk_brief(content)

        for chunk in chunks:
            text = chunk["text"]
            section = chunk["section"]
            if len(text) < 10: continue

            # 임베딩 생성
            enriched_text = f"[{doc_type} - {section}] {text}"
            vector = model.encode(enriched_text, normalize_embeddings=True).tolist()

            action = {
                "_index": index_name,
                "_source": {
                    "file_name": file_name,
                    "section_title": section,
                    "para_text": text,
                    "doc_type": doc_type,
                    "para_vector": vector
                }
            }
            actions.append(action)

    # 3) 대량 삽입
    if actions:
        success, _ = helpers.bulk(es, actions)
        return success, f"{len(files)}개 파일에서 {success}개 문단 저장 완료"

    return 0, "저장할 내용이 없습니다."