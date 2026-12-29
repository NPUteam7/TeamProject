
from openai import OpenAI
from app.config import NPU_BASE_URL, NPU_API_KEY, NPU_MODEL

client = OpenAI(
    base_url=NPU_BASE_URL,
    api_key=NPU_API_KEY,
    timeout=120.0,
    max_retries=0
)

print("서버 주소:", NPU_BASE_URL)
print("모델 이름:", NPU_MODEL)

try:
    response = client.chat.completions.create(
        model=NPU_MODEL,
        messages=[
            {
                "role": "user",
                "content": "안녕하세요. 간단하게 자기소개를 해 주세요."
            }
        ]
    )

    print("모델 호출 성공!")
    print("답변:", response.choices[0].message.content)

except Exception as e:
    print("오류 유형:", type(e).__name__)
    print("오류 내용:", str(e))

    if hasattr(e, "response"):
        print("요청 주소:", e.response.request.url)
        print("응답 코드:", e.response.status_code)
        print("응답 내용:", e.response.text)
