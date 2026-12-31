"""Call a model and get a checked, structured answer. Every completed call is logged."""

import json
import os
import time

from openai import OpenAI
from pydantic import BaseModel

from collect import DATA_DIR

BASE_URL = "https://api.scaleway.ai/v1"
TIMEOUT_SECONDS = 60
CALLS_LOG = DATA_DIR / "model_calls.jsonl"


def create_client() -> OpenAI:
    return OpenAI(
        base_url=BASE_URL,
        api_key=os.environ["SCW_SECRET_KEY"],
        timeout=TIMEOUT_SECONDS,
        max_retries=3,
    )


def ask[Answer: BaseModel](
    client: OpenAI,
    model: str,
    system_prompt: str,
    content: str,
    answer_type: type[Answer],
    subject: str,
    max_tokens: int,
) -> Answer:
    """Make one model call. Raise an error if the answer is cut or does not match answer_type.

    "subject" says what the call is about, for the log. "max_tokens" includes the thinking of the models that reason first.
    """
    start = time.monotonic()
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        max_tokens=max_tokens,
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": content}],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": answer_type.__name__.lower(),
                "strict": True,
                "schema": answer_type.model_json_schema(),
            },
        },
    )
    choice = response.choices[0]
    answer = (choice.message.content or "").strip()
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": model,
        "subject": subject,
        "finish_reason": choice.finish_reason,
        "answer": answer,
        "input_tokens": response.usage.prompt_tokens,
        "output_tokens": response.usage.completion_tokens,
        "seconds": round(time.monotonic() - start, 2),
    }
    with CALLS_LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")

    if choice.finish_reason != "stop":
        raise ValueError(f"incomplete answer: {choice.finish_reason}")
    return answer_type.model_validate_json(answer)
