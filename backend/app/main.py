import logging
from contextlib import asynccontextmanager
from typing import Optional, List
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import engine, Base, get_db
from app.models import Summoner, Match, JokerBuild
from app.services.scheduler import start_scheduler, shutdown_scheduler

# 로깅 설정
logger = logging.getLogger("main")
logging.basicConfig(level=logging.INFO)

# 1. FastAPI 기동 시 DB 테이블 자동 매핑 생성 및 백그라운드 스케줄러 기동
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("데이터베이스 스키마 생성 중...")
    Base.metadata.create_all(bind=engine)
    
    logger.info("백그라운드 스케줄러 구동 중...")
    start_scheduler()
    
    yield
    
    logger.info("백그라운드 스케줄러 종료 중...")
    shutdown_scheduler()

app = FastAPI(
    title="OTP.build API Server",
    description="최상위 랭커 장인 빌드 및 뉴메타 큐레이션 API",
    version="1.0.0",
    lifespan=lifespan
)

# 2. CORS 설정 (프론트엔드 연동)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "OTP.build"}

# ==========================================
# 3. API 엔드포인트 구현
# ==========================================

@app.get("/api/champion/{champion_id}/rankers")
def get_champion_rankers(champion_id: int, db: Session = Depends(get_db)):
    """
    특정 챔피언에 등록된 장인 소환사 목록 조회 (Mastery Score 내림차순)
    및 개별 장인들의 주 플레이 라인을 동적으로 산출하여 함께 반환
    """
    summoners = db.query(Summoner)\
        .filter(Summoner.most_champion_id == champion_id)\
        .order_by(Summoner.mastery_score.desc())\
        .all()
    
    result = []
    for s in summoners:
        # 이 소환사가 최근 해당 챔피언으로 가장 많이 간 라인을 동적 탐색
        most_played_lane_query = db.query(Match.lane, func.count(Match.id))\
            .filter(Match.summoner_id == s.summoner_id, Match.champion_id == champion_id)\
            .group_by(Match.lane)\
            .order_by(func.count(Match.id).desc()).first()
        
        most_lane = most_played_lane_query[0] if most_played_lane_query else "UNKNOWN"
        
        result.append({
            "id": s.id,
            "summoner_name": s.riot_id_name,
            "riot_id": f"{s.riot_id_name}#{s.riot_id_tagline}",
            "summoner_id": s.summoner_id, # puuid 연동
            "tier": s.tier,
            "rank": s.rank,
            "lp": s.league_points,
            "win_rate": s.win_rate,
            "most_champion_id": s.most_champion_id,
            "most_ratio": s.most_champion_ratio,
            "mastery_score": s.mastery_score,
            "mastery_grade": s.mastery_grade,
            "is_otp": s.is_otp,
            "most_champion_play_count": s.most_champion_play_count,
            "lane": most_lane
        })
    return result



@app.get("/api/search/autocomplete")
def autocomplete(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    """
    소환사명 또는 챔피언 통합 자동완성 검색 기능
    """
    # 장인 소환사명 매칭 조회
    summoners = db.query(Summoner)\
        .filter(Summoner.riot_id_name.ilike(f"%{q}%"))\
        .limit(10).all()
    
    results = []
    for s in summoners:
        results.append({
            "type": "summoner",
            "name": s.riot_id_name,
            "riot_id": f"{s.riot_id_name}#{s.riot_id_tagline}",
            "summoner_id": s.summoner_id,
            "most_champion_id": s.most_champion_id,
            "tier": s.tier
        })
        
    return results


@app.get("/api/champion/{champion_id}")
def get_champion_details(
    champion_id: int, 
    lane: Optional[str] = None, 
    counter_champion_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    특정 챔피언의 포지션별 룬/스펠/스킬 빌드 및 구매 타임라인 분석 데이터 조회 (상대 챔피언 필터링 포함)
    """
    query = db.query(Match).filter(Match.champion_id == champion_id)
    
    # 1. 라인별 탭 필터링 (미지정시 최다 플레이 라인을 메인 라인으로 자동 감지)
    if not lane:
        most_played_lane = db.query(Match.lane, func.count(Match.id))\
            .filter(Match.champion_id == champion_id)\
            .group_by(Match.lane)\
            .order_by(func.count(Match.id).desc()).first()
        if most_played_lane:
            lane = most_played_lane[0]
        else:
            raise HTTPException(status_code=404, detail="해당 챔피언에 대해 수집된 플레이 데이터가 없습니다.")

    query = query.filter(Match.lane == lane.upper())

    # 2. 상대 카운터 챔피언 필터링 적용
    if counter_champion_id:
        query = query.filter(Match.opponent_champion_id == counter_champion_id)

    matches = query.order_by(Match.game_creation.desc()).all()
    if not matches:
        return {
            "lane": lane,
            "total_matches": 0,
            "runes": {},
            "spells": {},
            "items_timeline": [],
            "skills_tree": []
        }

    # 3. 통계 집계 연산 (최빈 룬 세팅 및 스펠 추출)
    # 실제 프로덕션 수준에서는 다수의 매치를 분석하여 최빈값을 도출
    # 본 코드에서는 가장 최근의 승리 매칭 데이터 및 전체 흐름 통계화 처리
    optimal_match = next((m for m in matches if m.win), matches[0])

    # 아이템 구매 빈도 및 타임라인 집계
    item_stats = {}
    for m in matches:
        for event in m.items_timeline.get("buy_events", []):
            item_id = event["item_id"]
            if item_id not in item_stats:
                item_stats[item_id] = {"count": 0, "timestamps": []}
            item_stats[item_id]["count"] += 1
            item_stats[item_id]["timestamps"].append(event["timestamp_min"])

    aggregated_items = []
    for item_id, stats in item_stats.items():
        avg_time = sum(stats["timestamps"]) / len(stats["timestamps"])
        aggregated_items.append({
            "item_id": item_id,
            "buy_count": stats["count"],
            "avg_buy_time_min": round(avg_time, 1)
        })
    # 구매 비율이 높은 순서로 정렬
    aggregated_items = sorted(aggregated_items, key=lambda x: x["buy_count"], reverse=True)[:15]

    return {
        "champion_id": champion_id,
        "lane": lane,
        "total_matches": len(matches),
        "runes": optimal_match.runes,
        "spells": optimal_match.spells,
        "items_timeline": aggregated_items,
        "skills_tree": optimal_match.skills_tree,
        "is_joker_build": any(m.is_joker_build for m in matches)
    }

@app.get("/api/summoner/{summoner_id}/build")
def get_summoner_champion_build(summoner_id: str, champion_id: int, db: Session = Depends(get_db)):
    """
    특정 장인의 매치 데이터를 토대로 개인 최빈 빌드(룬, 스펠, 템트리, 스킬트리)를 합산 분석하여 제공
    """
    # 1. 이 장인이 플레이한 이 챔피언의 매치 리스트 조회
    matches = db.query(Match)\
        .filter(Match.summoner_id == summoner_id, Match.champion_id == champion_id)\
        .order_by(Match.game_creation.desc())\
        .all()
    
    if not matches:
        raise HTTPException(status_code=404, detail="해당 장인의 매치 데이터를 찾을 수 없습니다.")
    
    # 2. 룬 통계 집계 (최빈 룬세팅)
    runes_stats = {}
    for m in matches:
        r_data = m.runes
        if not r_data:
            continue
        # selections 리스트를 hashable한 튜플로 치환하여 카운트
        r_key = (r_data.get("primary_style"), r_data.get("sub_style"), tuple(r_data.get("selections", [])))
        runes_stats[r_key] = runes_stats.get(r_key, 0) + 1
    
    most_rune_key = max(runes_stats, key=runes_stats.get) if runes_stats else (None, None, ())
    most_rune = {
        "primary_style": most_rune_key[0],
        "sub_style": most_rune_key[1],
        "selections": list(most_rune_key[2])
    }
    
    # 3. 스펠 통계 집계
    spells_stats = {}
    for m in matches:
        s_data = m.spells
        if not s_data:
            continue
        s_key = (s_data.get("spell1_id"), s_data.get("spell2_id"))
        spells_stats[s_key] = spells_stats.get(s_key, 0) + 1
    
    most_spell_key = max(spells_stats, key=spells_stats.get) if spells_stats else (None, None)
    most_spells = {
        "spell1_id": most_spell_key[0],
        "spell2_id": most_spell_key[1]
    }
    
    # 4. 스킬 트리 통계 (최빈 스킬 트리)
    skills_stats = {}
    for m in matches:
        sk_data = m.skills_tree
        if not sk_data:
            continue
        sk_key = tuple(sk_data.get("order", []))
        skills_stats[sk_key] = skills_stats.get(sk_key, 0) + 1
        
    most_skills_key = max(skills_stats, key=skills_stats.get) if skills_stats else ()
    most_skills = {
        "order": list(most_skills_key)
    }
    
    # 5. 아이템 타임라인 분석 (평균 구매 시간별로 아이템 그룹화)
    item_buy_times = {}
    for m in matches:
        item_timeline = m.items_timeline
        if not item_timeline or "buy_events" not in item_timeline:
            continue
        for ev in item_timeline["buy_events"]:
            i_id = ev.get("item_id")
            t_min = ev.get("timestamp_min")
            if i_id not in item_buy_times:
                item_buy_times[i_id] = []
            item_buy_times[i_id].append(t_min)
            
    items_timeline_result = []
    for i_id, times in item_buy_times.items():
        avg_time = round(sum(times) / len(times), 1)
        items_timeline_result.append({
            "item_id": i_id,
            "avg_buy_time_min": avg_time,
            "buy_count": len(times)
        })
    items_timeline_result.sort(key=lambda x: x["avg_buy_time_min"])
    
    # 메인 라인 판단
    lane_counts = {}
    for m in matches:
        lane_counts[m.lane] = lane_counts.get(m.lane, 0) + 1
    primary_lane = max(lane_counts, key=lane_counts.get) if lane_counts else "UNKNOWN"
    
    return {
        "summoner_id": summoner_id,
        "champion_id": champion_id,
        "lane": primary_lane,
        "total_matches": len(matches),
        "runes": most_rune,
        "spells": most_spells,
        "skills_tree": most_skills,
        "items_timeline": items_timeline_result,
        "is_joker_build": any(m.is_joker_build for m in matches)
    }

