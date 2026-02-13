import json
import re
from collections import defaultdict
from backend.app.services.llm_engine import get_llm_model, get_emb_model

# [Step 1] 질의 이해
QUNDER_SYS = """너는 법률 검색 시스템의 질의 분석 모듈이다.
사용자 질문을 법률적 검색 구조로 변환하라.

규칙:
- 반드시 JSON 형식으로만 출력
- 모르면 null
- 추측 금지
- 형사/민사/가사 중 하나는 반드시 선택

출력 예시:
{"file_type": "판결문", "major_category": "형사", "intent": "폭행 판결문 검색", "keywords": ["폭행", "상해"]}
"""

# [Step 2] 질의 재작성
QREWRITE_SYS = """너는 법률 검색 질의 재작성 모듈이다.
추상적 질의를 실제 판결문·서면에 등장하는 표현으로 구체화하라.
설명 없이 결과만 출력하라.
"""

# [Step 3] 복합 질의 분해
QDECOMP_SYS = """하나의 질의에 여러 법률 쟁점이 포함된 경우,
쟁점별로 독립적인 검색 질의로 분해하라.
JSON 형식: {"sub_queries": ["질의1", "질의2"]}
"""

# [Step 4.5] 요약
SUMMARY_SYS = """너는 법률 사건 요약 전문가다.
주어진 텍스트를 읽고, **"이 사건은 [핵심 혐의/쟁점]에 관한 내용입니다."** 형식의 한 문장으로 요약하라.
절대 길게 쓰지 말고 핵심만 간단히 요약할 것."""

# [Step 5] 근거 기반 QA
ANSWER_SYS = """너는 법률 QA 답변 생성 모듈이다.
아래 제공된 근거 문단에서만 답변을 생성하라.

규칙:
- 근거 없는 내용 생성 금지
- 각 주장마다 근거 문단 ID 또는 파일명을 명시
"""


def extract_json(text):
    """LLM 출력에서 JSON 부분만 추출"""
    try:
        start = text.find('{')
        end = text.rfind('}') + 1
        return json.loads(text[start:end])
    except:
        return {}


def llm_gen(sys_prompt, user_prompt, max_tokens=512):
    """LLM 생성 헬퍼 함수"""
    llm = get_llm_model()
    if llm is None:
        raise Exception("모델이 로드되지 않았습니다.")

    prompt = f"<system>\n{sys_prompt}\n</system>\n<user>\n{user_prompt}\n</user>\n<assistant>\n"
    output = llm(
        prompt,
        max_tokens=max_tokens,
        stop=["</assistant>"],
        temperature=0.1
    )
    return output["choices"][0]["text"].strip()


def run_rag_pipeline(es, index_name, query):
    logs = []

    try:
        llm = get_llm_model()
        emb_model = get_emb_model()
        if llm is None:
            return {"answer": "모델 파일이 없어서 답변을 생성할 수 없습니다.", "logs": ["모델 로드 실패"], "evidence": []}
    except Exception as e:
        return {"answer": f"모델 로딩 중 에러 발생: {str(e)}", "logs": logs, "evidence": []}

    logs.append(f"[Start] 질문 수신: {query}")

    # [Step 1] 질의 분석
    try:
        parsed_json = extract_json(llm_gen(QUNDER_SYS, query))
        intent = parsed_json.get('intent', 'N/A')
        keywords = parsed_json.get('keywords', [])
        category = parsed_json.get('major_category', 'N/A')
        target_type = parsed_json.get('file_type')

        log_msg = f"[Step 1] 질의 분석 완료\n  - 의도: {intent}\n  - 키워드: {keywords}\n  - 분류: {category}"
        logs.append(log_msg)
    except Exception as e:
        logs.append(f"[Step 1] 분석 실패 (기본 검색 진행): {str(e)}")
        target_type = None

    # [Step 2] 질의 재작성
    rewritten_q = query  # 기본값
    try:
        rewritten_q = llm_gen(QREWRITE_SYS, f"질문: {query}\n분석정보: {parsed_json}")
        logs.append(f"[Step 2] ✍️ 질의 재작성\n  - '{query}' -> '{rewritten_q}'")
    except:
        logs.append("[Step 2] 재작성 건너뜀")

    # [Step 3] 검색 쿼리 확장
    queries = [rewritten_q]
    try:
        decomp = extract_json(llm_gen(QDECOMP_SYS, rewritten_q))
        if decomp.get("sub_queries"):
            queries = decomp.get("sub_queries")
            logs.append(f"[Step 3] 🔍 검색 쿼리 분해 ({len(queries)}개)\n  - " + "\n  - ".join(queries))
    except:
        pass

    # [Step 4] 벡터 검색 수행

    candidate_paras = []
    seen_ids = set()

    for q in queries:
        q_vec = emb_model.encode(f"query: {q}", normalize_embeddings=True).tolist()
        knn_query = {
            "field": "para_vector",
            "query_vector": q_vec,
            "k": 10,
            "num_candidates": 50
        }

        try:
            resp = es.search(index=index_name, knn=knn_query, size=10)
            hits = resp['hits']['hits']

            for hit in hits:
                score = hit['_score']
                src = hit['_source']

                # 가중치 로직 (제목이나 섹션에 키워드가 있으면 점수 ↑)
                final_score = float(score)
                sec_title = src.get('section_title', '')
                if any(k in sec_title for k in ["주장", "판결", "이유", "결론"]):
                    final_score *= 1.1

                # 중복 제거
                para_id = f"{src.get('doc_id')}_{src.get('para_text')[:10]}"
                if para_id not in seen_ids:
                    candidate_paras.append((final_score, src))
                    seen_ids.add(para_id)

        except Exception as e:
            logs.append(f"검색 중 에러: {str(e)}")

    # 상위 5개 선정
    candidate_paras.sort(key=lambda x: x[0], reverse=True)
    top_docs = candidate_paras[:5]

    logs.append(f"[Step 4] 문서 검색 완료: 총 {len(top_docs)}건 확보")

    # [Step 4.5] 문서 요약 및 근거 정리

    evidence = []
    context_text = ""

    for i, (score, src) in enumerate(top_docs):
        file_name = src.get('file_name', 'Unknown')
        content = src.get('para_text', '')
        section = src.get('section_title', '본문')

        # 문서 요약 생성 (LLM 사용)
        ai_summary = "요약 불가"
        try:
            ai_summary = llm_gen(SUMMARY_SYS, content, max_tokens=100)
        except:
            pass

        logs.append(f"  └─ 문서{i + 1}: {file_name} [{section}]\n     (AI 요약: {ai_summary})")

        evidence.append({
            "title": f"{file_name} ({section})",
            "score": round(score, 4),
            "content": f"[AI 요약]: {ai_summary}\n\n[원문]: {content}"
        })

        context_text += f"\n[문서 {i + 1} | {file_name}]\n{content}\n"

    if not evidence:
        return {"answer": "관련된 문서를 찾을 수 없습니다.", "logs": logs, "evidence": []}

    # [Step 5] 최종 답변 생성

    logs.append("[Step 5] 최종 답변 작성 중...")

    final_input = f"질문: {query}\n\n[검색된 법률 근거]:\n{context_text}"
    answer = llm_gen(ANSWER_SYS, final_input, max_tokens=1024)

    logs.append("모든 프로세스 완료")

    return {
        "answer": answer,
        "logs": logs,
        "evidence": evidence
    }