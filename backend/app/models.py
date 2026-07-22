from datetime import datetime
from typing import Any, Dict
from sqlalchemy import String, Integer, Float, Boolean, DateTime, BigInteger
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from app.database import Base

class Summoner(Base):
    """
    대한민국(KR) 서버의 다이아몬드 2 이상 장인 소환사 정보 테이블
    """
    __tablename__ = "summoners"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    summoner_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    puuid: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    riot_id_name: Mapped[str] = mapped_column(String(100), nullable=False)
    riot_id_tagline: Mapped[str] = mapped_column(String(50), nullable=False)
    tier: Mapped[str] = mapped_column(String(50), nullable=False)  # DIAMOND, MASTER, GRANDMASTER, CHALLENGER
    rank: Mapped[str] = mapped_column(String(10), nullable=False)  # I, II, III, IV
    league_points: Mapped[int] = mapped_column(Integer, default=0)
    win_rate: Mapped[float] = mapped_column(Float, nullable=False)  # >= 52% (장인 기준)
    most_champion_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    most_champion_play_count: Mapped[int] = mapped_column(Integer, default=0)
    most_champion_ratio: Mapped[float] = mapped_column(Float, nullable=False)  # >= 50% (장인 기준)
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0)
    mastery_grade: Mapped[str] = mapped_column(String(10), default="A")
    is_otp: Mapped[bool] = mapped_column(Boolean, default=False)
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Match(Base):
    """
    수집된 장인들의 개별 매치 이력 및 빌드 분석 정보 테이블
    """
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    summoner_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    champion_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    lane: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # TOP, JUNGLE, MIDDLE, BOTTOM, UTILITY
    game_creation: Mapped[int] = mapped_column(BigInteger, nullable=False)
    win: Mapped[bool] = mapped_column(Boolean, nullable=False)
    
    # Riot API 복합 반정형 데이터를 효과적으로 쿼리 및 파싱하기 위해 JSONB 사용
    runes: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)  # {primary_style, sub_style, selections: []}
    items_timeline: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)  # {buy_events: [{item_id, timestamp_min}]}
    skills_tree: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)  # {order: [Q, W, E, Q...], max_order: [Q, W, E]}
    spells: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)  # {spell1_id, spell2_id}
    
    opponent_champion_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)  # 상대 라인 챔피언 (카운터 분석용)
    is_joker_build: Mapped[bool] = mapped_column(Boolean, default=False, index=True)  # 조커픽 여부 플래그
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class JokerBuild(Base):
    """
    조커/뉴메타 매치업 검증 결과 테이블 (뉴메타 연구소 데이터 소스)
    """
    __tablename__ = "joker_builds"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    summoner_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    champion_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    lane: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    play_count: Mapped[int] = mapped_column(Integer, default=0)  # 해당 챔피언-라인 시즌 판수 (>= 30판 검증)
    win_rate: Mapped[float] = mapped_column(Float, default=0.0)  # 해당 챔피언-라인 승률 (>= 55% 검증)
    verified_ratio: Mapped[float] = mapped_column(Float, default=0.0)  # 최근 10게임 중 해당 라인 플레이 빈도 (>= 70% 검증)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)  # 모든 필터 조건 충족 시 True
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
