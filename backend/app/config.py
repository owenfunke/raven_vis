from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ENV_FILE_PATH = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    app_name: str = Field(default="Raven Retrosynthesis API", alias="APP_NAME")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    llm_provider: Literal["raven", "openai"] = Field(default="raven", alias="LLM_PROVIDER")

    raven_ssh_host: str | None = Field(default=None, alias="RAVEN_SSH_HOST")
    raven_ssh_port: int = Field(default=22, alias="RAVEN_SSH_PORT")
    raven_ssh_user: str | None = Field(default=None, alias="RAVEN_SSH_USER")
    raven_ssh_private_key_path: str | None = Field(default=None, alias="RAVEN_SSH_PRIVATE_KEY_PATH")
    raven_ssh_password: str | None = Field(default=None, alias="RAVEN_SSH_PASSWORD")
    raven_remote_workdir: str | None = Field(default=None, alias="RAVEN_REMOTE_WORKDIR")
    raven_remote_command_template: str | None = Field(default=None, alias="RAVEN_REMOTE_COMMAND_TEMPLATE")
    raven_timeout_seconds: int = Field(default=90, alias="RAVEN_TIMEOUT_SECONDS")

    raven_ssh_known_hosts_path: str | None = Field(default=None, alias="RAVEN_SSH_KNOWN_HOSTS_PATH")
    raven_strict_host_key_checking: bool = Field(default=True, alias="RAVEN_STRICT_HOST_KEY_CHECKING")
    raven_max_retries: int = Field(default=1, alias="RAVEN_MAX_RETRIES")
    raven_retry_backoff_ms: int = Field(default=1000, alias="RAVEN_RETRY_BACKOFF_MS")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    openai_timeout_seconds: int = Field(default=60, alias="OPENAI_TIMEOUT_SECONDS")
    openai_max_tokens: int = Field(default=1200, alias="OPENAI_MAX_TOKENS")

    @field_validator("raven_remote_command_template")
    @classmethod
    def validate_command_template(cls, value: str | None) -> str | None:
        if not value:
            return value
        accepted_prompt_tokens = ["{prompt}", "{prompt_b64}", "{prompt_json}", "{prompt_json_shlex}"]
        if not any(token in value for token in accepted_prompt_tokens):
            token_list = ", ".join(accepted_prompt_tokens)
            raise ValueError(
                "RAVEN_REMOTE_COMMAND_TEMPLATE must include one prompt placeholder: "
                f"{token_list}"
            )
        return value

    @model_validator(mode="after")
    def validate_ssh_auth(self) -> "Settings":
        if self.llm_provider == "openai":
            if not self.openai_api_key:
                raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
            return self

        required_raven_fields = {
            "RAVEN_SSH_HOST": self.raven_ssh_host,
            "RAVEN_SSH_USER": self.raven_ssh_user,
            "RAVEN_REMOTE_WORKDIR": self.raven_remote_workdir,
            "RAVEN_REMOTE_COMMAND_TEMPLATE": self.raven_remote_command_template,
        }
        missing = [name for name, value in required_raven_fields.items() if not value]
        if missing:
            raise ValueError(
                "Missing required Raven SSH settings: " + ", ".join(missing)
            )

        has_key = bool(self.raven_ssh_private_key_path)
        has_password = bool(self.raven_ssh_password)
        if not has_key and not has_password:
            raise ValueError(
                "Provide SSH auth via RAVEN_SSH_PRIVATE_KEY_PATH or RAVEN_SSH_PASSWORD"
            )

        if has_key:
            path = Path(self.raven_ssh_private_key_path or "")
            if not path.exists():
                raise ValueError(
                    f"Private key path does not exist: {self.raven_ssh_private_key_path}"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise RuntimeError(f"Invalid environment configuration: {exc}") from exc
