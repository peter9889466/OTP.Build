import os
import sys

# psycopg2 Windows 한글 사용자 모든 환경변수 디코딩 크래시 방지 마스킹
for env_key, env_val in list(os.environ.items()):
    try:
        env_val.encode('utf-8').decode('ascii')
    except (UnicodeEncodeError, UnicodeDecodeError):
        if env_key == "PATH":
            valid_paths = []
            for path in env_val.split(";"):
                try:
                    path.encode('utf-8').decode('ascii')
                    valid_paths.append(path)
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            os.environ[env_key] = ";".join(valid_paths)
        elif env_key in ["APPDATA", "USERPROFILE", "HOMEPATH", "TEMP", "TMP"]:
            os.environ[env_key] = "C:\\Temp"
        else:
            del os.environ[env_key]


from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.config import settings

# 1. SQLAlchemy 2.0 대응 데이터베이스 커넥션 엔진 선언
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600
)


# 2. 개별 요청 처리를 위한 스레드 로컬 세션 팩토리 생성
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 3. SQLAlchemy 2.0 모던 선언적 모델 베이스 클래스 정의
class Base(DeclarativeBase):
    pass

# 4. FastAPI 종속성 주입(Dependency Injection)용 DB 세션 제너레이터 함수
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
