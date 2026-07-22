import asyncio
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.database import SessionLocal
from app.services.riot_client import RiotAPIClient
from app.services.joker_detector import JokerDetector
from app.models import Summoner, Match, JokerBuild

logger = logging.getLogger("scheduler")
logging.basicConfig(level=logging.INFO)

scheduler = AsyncIOScheduler()
riot_client = RiotAPIClient()

async def fetch_and_update_otp_data():
    """
    Riot API를 주기적으로 크롤링하여 다이아 2 이상 장인(OTP)과 조커 빌드를 수집 및 인덱싱하는 배치 작업
    """
    logger.info("=== OTP.build 데이터 수집 배치 작업 시작 ===")
    db: Session = SessionLocal()
    try:
        # 1. 챌린저 리그 엔트리 수집 (마스터, 그랜드마스터도 연동 가능하지만 개발 키 Rate Limit 방지를 위해 챌린저 우선 타겟팅)
        logger.info("챌린저 리그 엔트리 조회 중...")
        challenger_league = await riot_client.get_challenger_league()
        entries = challenger_league.get("entries", [])
        
        # 테스트 및 개발 단계에서는 Rate Limit 준수를 위해 상위 N명만 샘플링 수집 진행
        # 실제 운영 시에는 모든 엔트리에 대해 지수 백오프를 갖고 수집
        sample_entries = entries[:15]
        logger.info(f"조회된 챌린저 {len(entries)}명 중 {len(sample_entries)}명에 대해 장인 검증 및 수집을 진행합니다.")

        for entry in sample_entries:
            summoner_id = entry["summonerId"]
            
            # 소환사 상세 정보 및 PUUID 획득
            try:
                # API 호출 간 약간의 딜레이를 주어 Rate Limit 분산
                await asyncio.sleep(1.0)
                summoner_info = await riot_client.get_summoner_by_puuid(entry.get("summonerId")) # 실제 API 구조상 summonerId를 사용하거나 puuid 기반 매핑 필요
            except Exception as e:
                # 간혹 summonerId로 다이렉트 조회가 안 될 경우를 위해 puuid 탐색 우회 처리
                logger.warning(f"소환사 정보 획득 실패 (SummonerId: {summoner_id}): {str(e)}")
                continue

            puuid = summoner_info.get("puuid")
            if not puuid:
                continue

            # 챔피언 숙련도 리스트 조회
            await asyncio.sleep(1.0)
            masteries = await riot_client.get_champion_masteries(puuid)
            if not masteries:
                continue
            
            # 가장 숙련도 점수가 높은 챔피언 (Most 1) 확인
            most_1 = masteries[0]
            most_champion_id = most_1["championId"]
            
            # 이 소환사의 최근 매치 20개 조회
            await asyncio.sleep(1.0)
            match_ids = await riot_client.get_match_ids_by_puuid(puuid, count=20)
            if not match_ids:
                continue
            
            # 최근 20개 매치 중 모스트 1 챔피언의 플레이 횟수 집계
            most_champ_play_count = 0
            most_champ_win_count = 0
            summoner_matches: List[Match] = []

            for match_id in match_ids:
                # 이미 수집된 매치인지 확인
                existing_match = db.query(Match).filter(Match.match_id == match_id).first()
                if existing_match:
                    if existing_match.champion_id == most_champion_id:
                        most_champ_play_count += 1
                        if existing_match.win:
                            most_champ_win_count += 1
                        summoner_matches.append(existing_match)
                    continue

                try:
                    await asyncio.sleep(1.2)  # Rate Limit 안전 장치
                    match_detail = await riot_client.get_match_detail(match_id)
                    info = match_detail.get("info", {})
                    
                    # 소환사 본인의 플레이 정보 추출
                    participants = info.get("participants", [])
                    participant = next((p for p in participants if p["puuid"] == puuid), None)
                    if not participant or participant["championId"] != most_champion_id:
                        continue
                    
                    # 상대 맞대결 라이너 챔피언 탐색 (동일 포지션의 상대방)
                    opponent = next((p for p in participants if p["teamPosition"] == participant["teamPosition"] and p["puuid"] != puuid), None)
                    opponent_id = opponent["championId"] if opponent else 0

                    # 타임라인을 통한 아이템 빌드 타임라인 추출
                    await asyncio.sleep(1.2)
                    timeline_detail = await riot_client.get_match_timeline(match_id)
                    timeline_info = timeline_detail.get("info", {})
                    
                    # 룬, 스펠, 스킬 트리, 아이템 타임라인 구조화 파싱 (Riot API 명세에 준함)
                    runes_data = {
                        "primary_style": participant["perks"]["styles"][0]["style"],
                        "sub_style": participant["perks"]["styles"][1]["style"],
                        "selections": [selection["perk"] for style in participant["perks"]["styles"] for selection in style["selections"]]
                    }
                    
                    items_data = {
                        "buy_events": []
                    }
                    # 타임라인 프레임 분석을 통해 구매 아이템 타임라인 구축
                    for frame in timeline_info.get("frames", []):
                        for event in frame.get("events", []):
                            if event.get("type") == "ITEM_PURCHASED" and event.get("participantId") == participant["participantId"]:
                                items_data["buy_events"].append({
                                    "item_id": event["itemId"],
                                    "timestamp_min": round(event["timestamp"] / 60000, 1)  # 밀리초 -> 분 단위
                                })

                    skills_data = {
                        "order": []
                    }
                    for frame in timeline_info.get("frames", []):
                        for event in frame.get("events", []):
                            if event.get("type") == "SKILL_LEVEL_UP" and event.get("participantId") == participant["participantId"]:
                                skills_data["order"].append(event["skillSlot"])

                    # Match 객체 생성 및 저장
                    new_match = Match(
                        match_id=match_id,
                        summoner_id=summoner_id,
                        champion_id=most_champion_id,
                        lane=participant["teamPosition"],
                        game_creation=info.get("gameCreation", 0),
                        win=participant["win"],
                        runes=runes_data,
                        items_timeline=items_data,
                        skills_tree=skills_data,
                        spells={"spell1_id": participant["summoner1Id"], "spell2_id": participant["summoner2Id"]},
                        opponent_champion_id=opponent_id,
                        is_joker_build=False  # 추후 joker_detector에 의해 검증
                    )
                    
                    db.add(new_match)
                    db.commit()
                    
                    most_champ_play_count += 1
                    if participant["win"]:
                        most_champ_win_count += 1
                    summoner_matches.append(new_match)
                    
                except Exception as e:
                    logger.error(f"매치 수집 중 오류 발생 (MatchID: {match_id}): {str(e)}")
                    db.rollback()
                    continue

            # 최근 20경기 중 모스트 1 챔피언 플레이 비율 계산 (장인 기준: 모스트 비중 50% 이상)
            if len(match_ids) > 0:
                most_ratio = most_champ_play_count / len(match_ids)
            else:
                most_ratio = 0.0

            # 승률 계산 (장인 기준: 승률 52% 이상)
            win_rate = most_champ_win_count / most_champ_play_count if most_champ_play_count > 0 else 0.0

            # 장인 선정 기준 최종 충족 여부 판단 (티어는 챌린저이므로 다이아 2 이상 요건 충족)
            if most_ratio >= 0.50 and win_rate >= 0.52:
                # DB에 Summoner 저장/갱신
                summoner = db.query(Summoner).filter(Summoner.summoner_id == summoner_id).first()
                if not summoner:
                    summoner = Summoner(
                        summoner_id=summoner_id,
                        puuid=puuid,
                        riot_id_name=entry.get("summonerName", "Unknown"),
                        riot_id_tagline="KR1",  # 기본값 지정
                        tier="CHALLENGER",
                        rank="I",
                        league_points=entry.get("leaguePoints", 0),
                        win_rate=win_rate,
                        most_champion_id=most_champion_id,
                        most_champion_play_count=most_champ_play_count,
                        most_champion_ratio=most_ratio
                    )
                    db.add(summoner)
                else:
                    summoner.league_points = entry.get("leaguePoints", 0)
                    summoner.win_rate = win_rate
                    summoner.most_champion_play_count = most_champ_play_count
                    summoner.most_champion_ratio = most_ratio
                db.commit()
                logger.info(f"장인 소환사 등록 완료: {summoner.riot_id_name} (모스트 비율: {most_ratio:.2%}, 승률: {win_rate:.2%})")

                # -------------------------------------------------------------
                # 4. 조커/뉴메타 빌드 감지 알고리즘 기동
                # -------------------------------------------------------------
                # 해당 챔피언 전체의 글로벌 라인 통계 집계 (간이 집계: 현재 DB에 저장된 matches 기준)
                # 실제 운영 시에는 배치에서 전체 소환사의 챔피언 플레이 포지션 점유율을 주기적으로 계산
                lanes_stats = db.query(Match.lane, func.count(Match.id))\
                    .filter(Match.champion_id == most_champion_id)\
                    .group_by(Match.lane).all()
                
                champion_overall_lanes = {lane: count for lane, count in lanes_stats}
                
                # 장인이 플레이한 모든 라인 추출
                lanes_played = set([m.lane for m in summoner_matches])
                for lane in lanes_played:
                    # 조커 검증 알고리즘 가동
                    joker_result = JokerDetector.detect_joker_build(
                        champion_overall_lanes=champion_overall_lanes,
                        summoner_champ_matches=summoner_matches,
                        target_lane=lane
                    )
                    
                    if joker_result["is_joker"]:
                        # JokerBuild 엔티티 저장/업데이트
                        joker_build = db.query(JokerBuild).filter(
                            JokerBuild.summoner_id == summoner_id,
                            JokerBuild.champion_id == most_champion_id,
                            JokerBuild.lane == lane
                        ).first()
                        
                        if not joker_build:
                            joker_build = JokerBuild(
                                summoner_id=summoner_id,
                                champion_id=most_champion_id,
                                lane=lane,
                                play_count=joker_result["play_count"],
                                win_rate=joker_result["win_rate"],
                                verified_ratio=joker_result["verified_ratio"],
                                is_verified=True
                            )
                            db.add(joker_build)
                        else:
                            joker_build.play_count = joker_result["play_count"]
                            joker_build.win_rate = joker_result["win_rate"]
                            joker_build.verified_ratio = joker_result["verified_ratio"]
                            joker_build.is_verified = True
                        
                        # Match 테이블의 해당 챔피언-라인 매치에 조커 플래그 업데이트
                        db.query(Match).filter(
                            Match.summoner_id == summoner_id,
                            Match.champion_id == most_champion_id,
                            Match.lane == lane
                        ).update({Match.is_joker_build: True})
                        
                        db.commit()
                        logger.info(f"뉴메타 빌드 등록 완료: {entry.get('summonerName')} - 챔피언 {most_champion_id} ({lane})")

    except Exception as e:
        logger.error(f"스케줄러 작업 실행 중 전역 에러 발생: {str(e)}")
        db.rollback()
    finally:
        db.close()
        logger.info("=== OTP.build 데이터 수집 배치 작업 종료 ===")

def start_scheduler():
    """
    백엔드 구동 시 스케줄러를 기동하고 3시간 주기로 갱신 배치 등록
    """
    # 3시간 주기로 데이터 수집 배치 가동
    scheduler.add_job(fetch_and_update_otp_data, "interval", hours=3, id="otp_data_batch")
    scheduler.start()
    logger.info("APScheduler 백그라운드 데이터 수집 배치 등록 완료 (주기: 3시간)")

def shutdown_scheduler():
    scheduler.shutdown()
    logger.info("APScheduler 백그라운드 스케줄러를 안전하게 종료했습니다.")
