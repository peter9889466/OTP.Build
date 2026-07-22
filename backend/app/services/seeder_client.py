import asyncio
import json
import os
import re
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from playwright.async_api import async_playwright
from app.services.riot_client import RiotAPIClient
from app.services.joker_detector import JokerDetector
from app.database import SessionLocal
from app.models import Summoner, Match, JokerBuild
from app.config import settings

RAW_DATA_PATH = os.path.join(os.path.dirname(__file__), "../../data/opgg_otp_raw.json")

class SeederClient:
    def __init__(self):
        self.riot_client = RiotAPIClient()


    async def scrape_opgg_rankers(self, champion_key: str, limit_per_champ: int = 10) -> List[Dict[str, Any]]:
        """
        1단계: Playwright를 구동하여 OP.GG의 특정 챔피언 페이지에서 장인들의 Riot ID 및 총 판수 목록을 파싱합니다.
        예: https://www.op.gg/champions/garen/build
        """
        url = f"https://www.op.gg/champions/{champion_key.lower()}/build"
        rankers = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            try:
                print(f"[{champion_key}] OP.GG 크롤링 시작: {url}")
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(3000)

                # OP.GG의 소환사 링크 셀렉터 (href에 /summoners/kr/가 포함된 a 태그)
                links = await page.locator('a[href*="/summoners/kr/"]').all()
                
                for link in links:
                    href = await link.get_attribute("href")
                    if not href:
                        continue
                    
                    # 1. 조상 노드를 탐색하여 총 판수 텍스트 획득 (Depth 2에 판수 정보 노출됨)
                    row_text = ""
                    row_el = link.locator("xpath=../..")
                    if await row_el.count() > 0:
                        row_text = await row_el.inner_text()
                    
                    # 판수 추출 (정규식: 숫자+Games/Played/게임/판/전)
                    plays = 100 # 기본값 지정 (필터 통과용)
                    plays_match = re.search(r"(\d+)\s*(Games|Played|게임|판|전)", row_text, re.IGNORECASE)
                    if plays_match:
                        plays = int(plays_match.group(1))
                    
                    # 2. URL에서 "소환사명-TAG" 추출
                    match = re.search(r"/summoners/kr/([^?#]+)", href)
                    if match:
                        encoded_raw = match.group(1)
                        from urllib.parse import unquote
                        decoded_raw = unquote(encoded_raw).strip()
                        
                        # "소환사명-TAG"를 "소환사명#TAG" 형태로 변경
                        if "-" in decoded_raw:
                            parts = decoded_raw.split("-")
                            tag = parts[-1]
                            name = "-".join(parts[:-1])
                            riot_id = f"{name}#{tag}"
                            
                            # 중복 방지 적재
                            if not any(r["riot_id"] == riot_id for r in rankers):
                                rankers.append({
                                    "riot_id": riot_id,
                                    "plays": plays
                                })
                                if len(rankers) >= limit_per_champ:
                                    break
                
                print(f"[{champion_key}] 긁어온 장인 계정 수: {len(rankers)}개 -> {rankers}")
            except Exception as e:
                print(f"[{champion_key}] OP.GG 크롤링 중 오류 발생: {e}")
            finally:
                await browser.close()
                
        return rankers

    async def save_raw_ids_to_file(self, champion_key: str, rankers: List[Dict[str, Any]]):
        """크롤링 데이터를 JSON 캐시 파일에 백업 저장 (중간 중단 대응)"""
        os.makedirs(os.path.dirname(RAW_DATA_PATH), exist_ok=True)
        data = {}
        if os.path.exists(RAW_DATA_PATH):
            try:
                with open(RAW_DATA_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except:
                pass
        
        data[champion_key] = rankers
        with open(RAW_DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    async def load_raw_ids_from_file(self, champion_key: str) -> List[Dict[str, Any]]:
        """캐시 파일에서 크롤링해둔 닉네임 목록을 읽어옵니다."""
        if not os.path.exists(RAW_DATA_PATH):
            return []
        try:
            with open(RAW_DATA_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get(champion_key, [])
        except:
            return []

    async def sync_summoner_and_matches(self, db: Session, ranker_data: Dict[str, Any], champion_id: int):
        """
        2단계: 특정 Riot ID와 총 판수 데이터를 받아 라이엇 API를 돌며, DB summoners 및 matches 테이블에 실 적재
        """
        riot_id = ranker_data.get("riot_id", "")
        opgg_plays = ranker_data.get("plays", 100)

        if "#" not in riot_id:
            print(f"[검증 제외] 올바르지 않은 Riot ID 형식: {riot_id}")
            return

        name, tagline = riot_id.split("#", 1)
        print(f"\n[Riot API 동기화] {name}#{tagline} (OP.GG 판수: {opgg_plays}전, 챔피언 ID: {champion_id}) 시작...")
        
        try:
            # 1. Account-V1으로 PUUID 조회
            account = await self.riot_client.get_account_by_riot_id(name, tagline)
            if not account or "puuid" not in account:
                print(f"[Riot API 오류] {name}#{tagline} 계정을 찾을 수 없습니다.")
                return
            puuid = account["puuid"]
            
            # API 호출 속도 조절 (1.2초 대기)
            await asyncio.sleep(1.2)
            
            # 2. League-V4로 랭크 티어 상세 정보 조회
            leagues = await self.riot_client.get_league_entries_by_puuid(puuid)
            
            summoner_id = puuid
            tier, rank, lp = "UNRANKED", "", 0
            for league in leagues:
                if league.get("queueType") == "RANKED_SOLO_5x5":
                    tier = league.get("tier", "UNRANKED")
                    rank = league.get("rank", "")
                    lp = league.get("leaguePoints", 0)
                    break
            
            # 기본 티어 필터 (에메랄드 이상만 등록)
            valid_tiers = ["EMERALD", "DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER"]
            if tier not in valid_tiers:
                print(f"[자격 제외] {name}#{tagline}의 티어가 에메랄드 이상이 아님: {tier} {rank}")
                return

            await asyncio.sleep(1.2)
            
            # 3. 숙련도 조회를 통해 이 소환사의 모스트 1 확인
            masteries = await self.riot_client.get_champion_masteries(puuid)
            if not masteries:
                print(f"[자격 제외] {name}#{tagline}의 숙련도 정보가 존재하지 않습니다.")
                return
            
            # Most 1 챔피언 검증
            most_1 = masteries[0]
            most_1_id = most_1.get("championId")
            
            if most_1_id != champion_id:
                print(f"[자격 제외] {name}#{tagline}의 모스트 1 챔피언이 대상 챔피언({champion_id})이 아님 (모스트 1 ID: {most_1_id})")
                return

            await asyncio.sleep(1.2)
            
            # 4. MATCH-V5로부터 최근 솔랭 20전 리스트 가져옴
            match_ids = await self.riot_client.get_match_ids_by_puuid(puuid, count=20)
            if not match_ids:
                print(f"[자격 제외] {name}#{tagline}의 매치 리스트가 비어 있습니다.")
                return

            champ_play_count = 0
            champ_wins = 0
            summoner_matches_db = []

            for m_id in match_ids:
                try:
                    await asyncio.sleep(1.2)
                    m = await self.riot_client.get_match_detail(m_id)
                    if not m:
                        continue
                    
                    info = m.get("info", {})
                    participants = info.get("participants", [])
                    
                    me = next((p for p in participants if p.get("puuid") == puuid), None)
                    if not me or me.get("championId") != champion_id:
                        continue
                        
                    champ_play_count += 1
                    is_win = me.get("win", False)
                    if is_win:
                        champ_wins += 1
                    
                    opponent = next((p for p in participants if p.get("teamPosition") == me.get("teamPosition") and p.get("puuid") != puuid), None)
                    opponent_id = opponent["championId"] if opponent else 0

                    await asyncio.sleep(1.2)
                    timeline_detail = await self.riot_client.get_match_timeline(m_id)
                    timeline_info = timeline_detail.get("info", {}) if timeline_detail else {}

                    runes_data = {
                        "primary_style": me["perks"]["styles"][0]["style"],
                        "sub_style": me["perks"]["styles"][1]["style"],
                        "selections": [selection["perk"] for style in me["perks"]["styles"] for selection in style["selections"]]
                    }

                    items_data = {"buy_events": []}
                    for frame in timeline_info.get("frames", []):
                        for event in frame.get("events", []):
                            if event.get("type") == "ITEM_PURCHASED" and event.get("participantId") == me["participantId"]:
                                items_data["buy_events"].append({
                                    "item_id": event["itemId"],
                                    "timestamp_min": round(event["timestamp"] / 60000, 1)
                                })

                    skills_data = {"order": []}
                    for frame in timeline_info.get("frames", []):
                        for event in frame.get("events", []):
                            if event.get("type") == "SKILL_LEVEL_UP" and event.get("participantId") == me["participantId"]:
                                skills_data["order"].append(event["skillSlot"])

                    db_match = Match(
                        match_id=m_id,
                        summoner_id=summoner_id,
                        champion_id=champion_id,
                        lane=me.get("teamPosition", "UNKNOWN"),
                        game_creation=info.get("gameCreation", 0),
                        win=is_win,
                        runes=runes_data,
                        items_timeline=items_data,
                        skills_tree=skills_data,
                        spells={"spell1_id": me["summoner1Id"], "spell2_id": me["summoner2Id"]},
                        opponent_champion_id=opponent_id,
                        is_joker_build=False
                    )
                    summoner_matches_db.append(db_match)
                except Exception as e:
                    print(f"[매치 수집 오류] {m_id} 개별 수집 중 오류: {e}")
                    continue

            # 5. 장인 자격 및 공식 점수 연산
            play_ratio = champ_play_count / len(match_ids) if len(match_ids) > 0 else 0
            champ_win_rate = (champ_wins / champ_play_count) if champ_play_count > 0 else 0
            
            # 기본 자격 필터 (에메랄드 이상, 챔피언 플레이 판수 >= 100, 플레이 비중 >= 40%, 챔피언 승률 >= 50%)
            if opgg_plays < 100:
                print(f"[자격 제외] 전체 챔피언 플레이 수가 100판 미만임: {opgg_plays}판")
                return
            if play_ratio < 0.40:
                print(f"[자격 제외] 최근 솔랭 집중 비율이 40% 미만임: {play_ratio * 100:.1f}%")
                return
            if champ_win_rate < 0.50:
                print(f"[자격 제외] 최근 챔피언 승률이 50% 미만임: {champ_win_rate * 100:.1f}%")
                return

            # A. 판수 점수 (20% 반영)
            if opgg_plays < 100:
                plays_score = 0
            elif opgg_plays < 300:
                plays_score = 50
            elif opgg_plays < 500:
                plays_score = 75
            else:
                plays_score = 100
            plays_weighted = plays_score * 0.20

            # B. 승률 점수 (30% 반영)
            wr_pct = champ_win_rate * 100
            if wr_pct < 50:
                wr_score = 0
            elif wr_pct < 55:
                wr_score = 50 + (wr_pct - 50) * 4  # 50% -> 50점, 55% -> 70점
            elif wr_pct < 60:
                wr_score = 70 + (wr_pct - 55) * 4  # 55% -> 70점, 60% -> 90점
            elif wr_pct < 65:
                wr_score = 90 + (wr_pct - 60) * 2  # 60% -> 90점, 65% -> 100점
            else:
                wr_score = 100
            wr_weighted = wr_score * 0.30

            # C. 티어 점수 (30% 반영)
            tier_scores = {
                "EMERALD": 50,
                "DIAMOND": 70,
                "MASTER": 85,
                "GRANDMASTER": 95,
                "CHALLENGER": 100
            }
            t_score = tier_scores.get(tier, 50)
            tier_weighted = t_score * 0.30

            # D. 집중도 점수 (20% 반영)
            ratio_weighted = (play_ratio * 100) * 0.20

            # 최종 100점 만점 장인 점수 합산
            mastery_score = round(plays_weighted + wr_weighted + tier_weighted + ratio_weighted, 1)

            # OTP 배지 부여 규칙
            is_otp = play_ratio >= 0.70

            # 장인 등급 분류 규칙
            mastery_grade = "A"
            
            is_master_plus = tier in ["MASTER", "GRANDMASTER", "CHALLENGER"]
            is_diamond_plus = tier in ["DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER"]
            
            if is_master_plus and champ_win_rate >= 0.58 and opgg_plays >= 500 and play_ratio >= 0.70:
                mastery_grade = "SSS"
            elif is_diamond_plus and champ_win_rate >= 0.55 and opgg_plays >= 300 and play_ratio >= 0.70:
                mastery_grade = "SS"
            elif champ_win_rate >= 0.53 and opgg_plays >= 150 and play_ratio >= 0.40:
                mastery_grade = "S"
            else:
                mastery_grade = "A"

            # 6. DB 최종 적재
            db_summoner = db.query(Summoner).filter(Summoner.summoner_id == summoner_id).first()
            if not db_summoner:
                db_summoner = Summoner(
                    summoner_id=summoner_id,
                    puuid=puuid,
                    riot_id_name=name,
                    riot_id_tagline=tagline,
                    tier=tier,
                    rank=rank,
                    league_points=lp,
                    most_champion_id=champion_id,
                    most_champion_play_count=opgg_plays,
                    most_champion_ratio=play_ratio,
                    win_rate=champ_win_rate,
                    mastery_score=mastery_score,
                    mastery_grade=mastery_grade,
                    is_otp=is_otp
                )
                db.add(db_summoner)
            else:
                db_summoner.tier = tier
                db_summoner.rank = rank
                db_summoner.league_points = lp
                db_summoner.most_champion_ratio = play_ratio
                db_summoner.win_rate = champ_win_rate
            
            db.commit()

            # 매치 테이블 적재 (중복 방지)
            for db_m in summoner_matches_db:
                existing = db.query(Match).filter(Match.match_id == db_m.match_id, Match.summoner_id == db_m.summoner_id).first()
                if not existing:
                    db.add(db_m)
            
            db.commit()
            print(f"-> [적재 성공] {name}#{tagline} 계정 및 매치 {len(summoner_matches_db)}개 DB 입력 완료.")


        except Exception as e:
            db.rollback()
            print(f"[오류] {riot_id} 적재 도중 예외 발생: {e}")
