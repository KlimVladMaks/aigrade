import os
import json
import httpx
import re

YANDEX_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"


class YandexGPT:
    def __init__(self):
        self.api_key = os.environ["YANDEX_API_KEY"]
        self.model_uri = os.environ["YANDEX_MODEL_URI"]

    def ask(self, messages, *, temperature=0.2, max_tokens=700) -> str:
        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "modelUri": self.model_uri,
            "completionOptions": {
                "stream": False,
                "temperature": temperature,
                "maxTokens": str(max_tokens),
            },
            "messages": messages,
        }

        with httpx.Client(timeout=30.0) as client:
            r = client.post(YANDEX_URL, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
        return data["result"]["alternatives"][0]["message"]["text"].strip()

    def ask_json(self, messages, *, temperature=0.0, max_tokens=700) -> dict:
        text = self.ask(messages, temperature=temperature, max_tokens=max_tokens).strip()

        # 1) снять ``` ``` или ```json ```
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"\s*```$", "", text).strip()

        # 2) пробуем распарсить как есть
        try:
            return json.loads(text)
        except Exception:
            pass

        # 3) fallback: вытащить первый JSON-объект из текста
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass

        return {"_error": "non_json", "raw": text}