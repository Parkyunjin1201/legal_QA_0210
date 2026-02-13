#⚖️ Legal-RAG: 문맥 인식 기반 법률 서면/판결문 QA 시스템
본 프로젝트는 단순 키워드 검색의 한계를 넘어, 사용자의 복합적인 질의를 법률적 맥락으로 해석하고 최적의 근거(판결문, 준비서면)를 탐색하여 신뢰할 수 있는 답변을 생성하는 한국어 특화 법률 RAG(Retrieval-Augmented Generation) 파이프라인입니다.

##📌 1. 문제 정의 (Problem Definition)
기존의 법률 검색 시스템은 다음과 같은 구조적 한계를 가집니다.

BM25 (키워드 기반): 단어 빈도 중심 검색으로 인해 "돈 안 갚는 사람"과 같은 추상적/일상적 표현의 법률적 의미를 반영하지 못함.

임베딩 기반 (유사도 기반): 문장의 표면적 유사성은 측정하나, 사용자의 구체적인 조건(결과를 원하는지, 주장을 원하는지) 충족 여부를 판단하지 못함.

복합 질의 처리 미흡: 하나의 질문에 여러 쟁점(폭행 + 합의금 + 양형)이 섞인 경우 검색 정확도가 급격히 하락함.

##🛠️ 2. 제안 방법 (Proposed Methodology)
🏗️ 시스템 아키텍처 및 파이프라인
사용 모델: nocturne23/gemma-3-12b-it-Q4_K_M-GGUF (Quantized)

STEP 1. 질의 이해 (Query Understanding)
기술: Zero-shot Instruction 기반 LLM 질의 분석 (JSON 변환)

핵심: 사용자 의도에 따라 file_type(판결문/준비서면), major_category(형사/민사/가사), intent, keywords 추출.

활용: 추출된 file_type은 이후 검색 리랭킹 단계에서 가중치 부여의 핵심 데이터로 활용됨.

STEP 2. 질의 재작성 (Query Rewriting)
목적: 추상적 질의를 실제 법률 문서에 등장하는 전문 용어로 변환.

예시: "남편이 때렸어요" → "배우자 폭행 및 상해, 가정폭력 처벌, 이혼 사유"

STEP 3. 복합 질의 분해 (Query Decomposition)
기술: 논리적으로 독립된 쟁점을 분석하여 하위 질의(Sub-queries)로 분해.

효과: 각 쟁점별 독립적인 KNN 벡터 검색 루프를 수행하여 검색 누락 및 노이즈 방지.

STEP 4. 문맥 인식 기반 계층형 검색 (Context-Aware Retrieval)
구조적 청킹: 정규표현식을 활용해 ['주문', '이유', '범죄사실'] 등 법률 문서 고유 헤더 기반으로 의미 단위 분할.

메타데이터 주입 임베딩: [문서타입-섹션명] 정보를 텍스트와 결합하여 임베딩 (사용 모델: KURE-v1 예정).

Elasticsearch 하이브리드 검색: HNSW 알고리즘 기반 Native Vector Search 활용.

휴리스틱 리랭킹(Heuristic Re-ranking):

섹션 가중치: 핵심 논리가 담긴 섹션(주장, 이유 등) 유사도 * 1.2배.

의도 가중치: STEP 1의 Target File Type 일치 시 유사도 * 1.3배.

STEP 5. 근거 기반 QA 생성 (Grounded Generation)
컨텍스트 증강: 선별된 Top-5 문단에 [문서명 | 섹션명] 정보를 머리말로 부착.

Hallucination 방지: 엄격한 부정 제약(근거 없는 내용 생성 금지) 및 답변 내 출처 명시 강제.

##💻 3. 주요 기술 스택 (Tech Stack)
Language: Python

Framework: Streamlit (UI), LangChain/LlamaIndex

Database: Elasticsearch (Vector Search & Boosting)

Model: Gemma-3-12b-it (LLM), KURE-v1 / multilingual-e5-base (Embedding)

##📈 4. 기대 효과
신뢰성 확보: 법리적 해석이 담긴 섹션을 우선 노출함으로써 LLM의 답변 정확도 향상.

사용자 친화적: 일상 언어를 전문 용어로 자동 변환하여 법률 전문가와 일반인 모두 사용 가능.

정교한 검색: 단순 유사도 검색에서 벗어나 메타데이터와 의도를 결합한 리랭킹으로 최적의 근거 탐색.
