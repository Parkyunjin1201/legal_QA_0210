from elasticsearch import Elasticsearch


# 괄호 안에 url 인자를 추가해서 외부에서 주소를 받을 수 있게 수정했습니다.
def get_es_client(url="http://localhost:9200"):
    try:
        # 전달받은 url을 사용해 연결 시도
        es = Elasticsearch(url, request_timeout=60)

        if es.ping():
            print(f"✅ Elasticsearch 연결 성공! ({url})")
            return es
        else:
            print(f"❌ 연결 실패: 서버는 찾았지만 응답이 없습니다. ({url})")
            return None
    except Exception as e:
        print(f"❌ Elasticsearch 연결 오류: {e}")
        return None


if __name__ == "__main__":
    get_es_client()