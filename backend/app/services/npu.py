
from openai import OpenAI
from app.config import NPU_BASE_URL, NPU_API_KEY, NPU_MODEL


def generate_answer(messages: list[dict]) -> str:
    client = OpenAI(
        base_url=NPU_BASE_URL,
        api_key=NPU_API_KEY,
        timeout=120.0,
        max_retries=0
    )

    response = client.chat.completions.create(
        model=NPU_MODEL,
        messages=messages,
        temperature=0.1,
        max_tokens=4096,
        # 생각하기를 켜면 생각하는 데 max_tokens를 다 써서 답이 비어 버린다
        extra_body={"chat_template_kwargs": {"enable_thinking": False}}
    )


    print("===== 생성 종료 이유 =====")
    print(response.choices[0].finish_reason)

    answer = response.choices[0].message.content

    if not answer or not answer.strip():
        raise ValueError("NPU 모델의 최종 답변이 비어 있습니다.")

    return answer
