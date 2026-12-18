"""OpenAI API 호출(표준 라이브러리만 씀). 키와 모델명은 .env의 OPENAI_API_KEY, OPENAI_MODEL에서 읽는다.
키는 서버 안에서만 쓰고 화면, 응답, 기록 어디에도 내보내지 않는다. 오류 글에도 키가 들어가지 않게 한다.
JSON 객체 하나로 답하게 하고(response_format), 받은 글을 JSON으로 읽어 돌려준다. 내용 검증은 부르는 쪽이 한다.
"""
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://api.openai.com/v1"
TIMEOUT_SECONDS = 60
RETRIES = 1   # 일시적인 오류(429, 5xx, 연결 실패)에 한 번 더 시도한다
MAX_REPLY_BYTES = 2_000_000


class LLMError(Exception):
    """LLM을 쓸 수 없을 때 낸다. 글은 사용자에게 보여도 되는 내용만 담는다(키, 요청 본문 없음)."""


def configured():
    """키와 모델명이 모두 .env에 있는지."""
    return bool(os.environ.get("OPENAI_API_KEY", "").strip() and os.environ.get("OPENAI_MODEL", "").strip())


def model_name():
    return os.environ.get("OPENAI_MODEL", "").strip()


def _request(body, base_url, key):
    return urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions", data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})


def complete_json(system, user, *, opener=urllib.request.urlopen):
    """system, user 글을 보내고 모델이 낸 JSON 객체를 dict로 돌려준다. 실패하면 LLMError.
    opener는 테스트에서 가짜 응답을 넣으려고 바꿀 수 있다."""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = model_name()
    if not key or not model:
        raise LLMError("AI 연결 정보(OPENAI_API_KEY, OPENAI_MODEL)가 .env에 없습니다.")
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip() or DEFAULT_BASE_URL
    body = {"model": model, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    last = "AI 응답을 받지 못했습니다."
    for attempt in range(RETRIES + 1):
        try:
            with opener(_request(body, base_url, key), timeout=TIMEOUT_SECONDS) as response:
                raw = response.read(MAX_REPLY_BYTES + 1)
            if len(raw) > MAX_REPLY_BYTES:
                raise LLMError("AI 응답이 너무 큽니다.")
            return _content(json.loads(raw.decode("utf-8")))
        except urllib.error.HTTPError as error:
            # 응답 본문에는 요청 내용이 들어 있을 수 있어 글로 옮기지 않는다. 상태 코드만 쓴다.
            if error.code in (401, 403):
                raise LLMError("AI 연결 정보가 올바르지 않습니다(키 또는 권한).") from None
            if error.code == 404:
                raise LLMError("AI 모델을 찾을 수 없습니다. .env의 OPENAI_MODEL을 확인하세요.") from None
            if error.code == 400:
                raise LLMError("AI가 요청을 받아들이지 않았습니다(모델 설정 확인 필요).") from None
            last = "AI 사용 한도에 걸렸거나 서버가 바쁩니다." if error.code == 429 else f"AI 서버 오류({error.code})."
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            last = "AI 서버에 연결하지 못했습니다."
        except (ValueError, UnicodeDecodeError):
            raise LLMError("AI 응답을 읽지 못했습니다.") from None
        if attempt < RETRIES:
            time.sleep(1.5)
    raise LLMError(last)


def _content(reply):
    """Chat Completions 응답에서 모델이 낸 JSON 객체를 꺼낸다."""
    try:
        choice = reply["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("AI 응답 형식이 올바르지 않습니다.") from None
    if message.get("refusal"):
        raise LLMError("AI가 이 요청에는 답하지 않았습니다.")
    if choice.get("finish_reason") == "length":
        raise LLMError("AI 응답이 중간에 잘렸습니다.")
    try:
        data = json.loads(message.get("content") or "")
    except ValueError:
        raise LLMError("AI 응답을 JSON으로 읽지 못했습니다.") from None
    if not isinstance(data, dict):
        raise LLMError("AI 응답 형식이 올바르지 않습니다.")
    return data
