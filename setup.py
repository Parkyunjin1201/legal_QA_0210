import os


def create_folders():
    # 만들고 싶은 폴더 목록
    folders = [
        "backend/app/api",  # API (FastAPI)
        "backend/app/core",  # 설정 파일
        "backend/app/services",  # RAG, 검색 로직
        "backend/models",  # AI 모델 저장소
        "frontend",  # 리액트 설치할 곳
        "elasticsearch",  # DB 설정
        "data"  # PDF 문서 넣을 곳
    ]

    for folder in folders:
        os.makedirs(folder, exist_ok=True)
        print(f"✅ 폴더 생성 완료: {folder}")

    # 빈 파일 생성 (패키지 인식용)
    open("backend/app/__init__.py", "w").close()
    open("backend/main.py", "w").close()  # 서버 실행 파일(껍데기)


if __name__ == "__main__":
    create_folders()