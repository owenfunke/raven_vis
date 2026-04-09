from dataclasses import dataclass

from openai import OpenAI

from app.config import Settings


class OpenAiExecutionError(Exception):
    pass


@dataclass
class OpenAiExecutionResult:
    content: str


class OpenAiRunner:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.openai_timeout_seconds,
        )

    def run(self, prompt: str) -> OpenAiExecutionResult:
        base_request = {
            "model": self.settings.openai_model,
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": "You must return only valid JSON with no extra commentary.",
                },
                {"role": "user", "content": prompt},
            ],
        }

        try:
            completion = self.client.chat.completions.create(
                **base_request,
                max_completion_tokens=self.settings.openai_max_tokens,
            )
        except Exception as exc:
            message = str(exc)
            if "max_completion_tokens" in message and "unsupported" in message.lower():
                try:
                    completion = self.client.chat.completions.create(
                        **base_request,
                        max_tokens=self.settings.openai_max_tokens,
                    )
                except Exception as retry_exc:
                    raise OpenAiExecutionError(f"OpenAI request failed: {retry_exc}") from retry_exc
            else:
                raise OpenAiExecutionError(f"OpenAI request failed: {exc}") from exc

        content = (completion.choices[0].message.content or "").strip()
        if not content:
            raise OpenAiExecutionError("OpenAI response was empty")

        return OpenAiExecutionResult(content=content)
