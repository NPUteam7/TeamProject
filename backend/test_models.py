from openai import OpenAI
from app.config import NPU_BASE_URL, NPU_API_KEY

client = OpenAI(
    base_url=NPU_BASE_URL,
    api_key=NPU_API_KEY,
    timeout=30.0,
    max_retries=0
)

try:
    models = client.models.list()

    print("서버 연결 성공!")

    for model in models.data:
        print(model.id)

except Exception as e:
    print("오류 유형:", type(e).__name__)
    print("오류 내용:", str(e))

    if hasattr(e, "response"):
        print("요청 주소:", e.response.request.url)
        print("응답 코드:", e.response.status_code)
        print("응답 내용:", e.response.text)