from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "错题喵 API"
    app_version: str = "0.1.0"
    app_env: str = "dev"
    api_prefix: str = "/api/v1"
    app_timezone: str = "Asia/Shanghai"

    database_url: str = (
        "postgresql+psycopg://cuotimiao:cuotimiao@127.0.0.1:5432/cuotimiao"
    )

    # IP 白名单
    allowed_ips: str = "127.0.0.1,::1"
    ip_allowlist_enabled: bool = True
    trust_proxy: bool = False

    cors_origins: str = (
        "http://localhost:1420,http://127.0.0.1:1420,"
        "tauri://localhost,https://tauri.localhost,http://tauri.localhost"
    )

    # 识别
    recognition_provider: str = "deepseek"  # mock | deepseek
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_api_key: str = ""
    deepseek_vision_model: str = "deepseek-flash"
    deepseek_ocr_enabled: bool = True
    deepseek_ocr_purpose: str = "text_recognition"
    deepseek_thinking: bool = False
    recognition_timeout_seconds: int = 30
    recognition_delay_ms: int = 1800
    vision_max_image_mb: int = 10
    vision_keep_original: bool = False

    upload_tmp_dir: str = "data/tmp/recognition"
    upload_dir: str = "data/uploads/recognition"
    log_level: str = "INFO"

    # 聊天 / Agent
    chat_provider: str = "deepseek"  # deepseek | mock
    deepseek_chat_model: str = "deepseek-flash"
    deepseek_chat_thinking: bool = False
    chat_timeout_seconds: int = 90
    chat_history_limit: int = 20
    chat_max_tool_rounds: int = 4
    chat_checkpoint_path: str = "data/chat_checkpoints.sqlite"

    @property
    def cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_ips_list(self) -> list[str]:
        return [item.strip() for item in self.allowed_ips.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
