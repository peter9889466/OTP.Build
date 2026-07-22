import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # 환경 변수 및 설정 필드 정의
    RIOT_API_KEY: str
    API_REGION: str = "kr"
    DATABASE_URL: str
    REDIS_URL: str

    # Pydantic v2 설정 방식 적용
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

# 글로벌 설정 객체 인스턴스화
settings = Settings()
