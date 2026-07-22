import asyncio
import logging
from typing import Any, Dict, List, Optional
import httpx
from app.config import settings

logger = logging.getLogger("riot_client")
logging.basicConfig(level=logging.INFO)

class RiotAPIClient:
    """
    Riot Games API 연동을 담당하는 비동기 HTTP 클라이언트
    Rate Limit 자동 감지 및 재시도 기능 탑재
    """
    def __init__(self):
        self.api_key = settings.RIOT_API_KEY
        self.headers = {
            "X-Riot-Token": self.api_key,
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Charset": "application/x-www-form-urlencoded; charset=UTF-8"
        }
        # KR 지역 호스트 및 아시아 광역 호스트 설정
        self.kr_host = "https://kr.api.riotgames.com"
        self.asia_host = "https://asia.api.riotgames.com"
        
        # HTTPX 비동기 클라이언트 초기화 (타임아웃 15초 기본 적용)
        self.client = httpx.AsyncClient(headers=self.headers, timeout=15.0)

    async def close(self):
        await self.client.aclose()

    async def _request(self, host: str, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{host}{path}"
        retries = 3
        backoff = 1.0

        for attempt in range(retries):
            try:
                response = await self.client.get(url, params=params)
                
                # Rate Limit (429) 처리
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", 5))
                    logger.warning(f"Riot API Rate Limit reached (429). Waiting for {retry_after} seconds...")
                    await asyncio.sleep(retry_after)
                    continue
                
                # 에러 감지
                if response.status_code != 200:
                    logger.error(f"Riot API Request Failed. Url: {url}, Status: {response.status_code}, Body: {response.text}")
                    response.raise_for_status()
                
                return response.json()
            
            except httpx.HTTPStatusError as e:
                if attempt == retries - 1:
                    raise e
                # 일반 5xx 에러 등의 경우 지수 백오프
                await asyncio.sleep(backoff)
                backoff *= 2.0
            except Exception as e:
                if attempt == retries - 1:
                    raise e
                await asyncio.sleep(backoff)
                backoff *= 2.0

    # ==========================================
    # 1. ACCOUNT-V1: Riot ID 기반 계정 매핑
    # ==========================================
    async def get_account_by_riot_id(self, game_name: str, tag_line: str) -> Dict[str, Any]:
        """Riot ID로 계정 PUUID 조회 (KR 서버 매치는 asia 호스트 사용)"""
        path = f"/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
        return await self._request(self.asia_host, path)

    # ==========================================
    # 2. SUMMONER-V4: 소환사 메타 정보 조회
    # ==========================================
    async def get_summoner_by_puuid(self, puuid: str) -> Dict[str, Any]:
        """PUUID로 소환사 기본 정보(id, name, level 등) 조회"""
        path = f"/lol/summoner/v4/summoners/by-puuid/{puuid}"
        return await self._request(self.kr_host, path)

    # ==========================================
    # 3. LEAGUE-V4: 리그 랭킹 데이터 수집
    # ==========================================
    async def get_challenger_league(self) -> Dict[str, Any]:
        """챌린저 솔로랭크 리그 정보 조회"""
        path = "/lol/league/v4/challengerleagues/by-queue/RANKED_SOLO_5x5"
        return await self._request(self.kr_host, path)

    async def get_grandmaster_league(self) -> Dict[str, Any]:
        """그랜드마스터 솔로랭크 리그 정보 조회"""
        path = "/lol/league/v4/grandmasterleagues/by-queue/RANKED_SOLO_5x5"
        return await self._request(self.kr_host, path)

    async def get_master_league(self) -> Dict[str, Any]:
        """마스터 솔로랭크 리그 정보 조회"""
        path = "/lol/league/v4/masterleagues/by-queue/RANKED_SOLO_5x5"
        return await self._request(self.kr_host, path)

    async def get_league_entries_by_tier(self, tier: str, division: str, page: int = 1) -> List[Dict[str, Any]]:
        """특정 티어/디비전의 소환사 리그 리스트 페이징 조회 (예: DIAMOND/II)"""
        path = f"/lol/league/v4/entries/by-queue/RANKED_SOLO_5x5/{tier}/{division}"
        return await self._request(self.kr_host, path, params={"page": page})

    async def get_league_entries_by_summoner(self, summoner_id: str) -> List[Dict[str, Any]]:
        """소환사 ID로 리그 정보(티어, 랭크, LP 등) 조회"""
        path = f"/lol/league/v4/entries/by-summoner/{summoner_id}"
        return await self._request(self.kr_host, path)

    async def get_league_entries_by_puuid(self, puuid: str) -> List[Dict[str, Any]]:
        """PUUID로 리그 정보(티어, 랭크, LP 등) 조회 (최신 API 명세)"""
        path = f"/lol/league/v4/entries/by-puuid/{puuid}"
        return await self._request(self.kr_host, path)

    # ==========================================


    # 4. CHAMPION-MASTERY-V4: 챔피언 숙련도 조회
    # ==========================================
    async def get_champion_masteries(self, puuid: str) -> List[Dict[str, Any]]:
        """소환사의 전체 챔피언 숙련도 리스트 조회 (모스트 챔피언 판별용)"""
        path = f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}"
        return await self._request(self.kr_host, path)

    # ==========================================
    # 5. MATCH-V5: 매치 리스트 및 상세 빌드 조회
    # ==========================================
    async def get_match_ids_by_puuid(self, puuid: str, start: int = 0, count: int = 20) -> List[str]:
        """소환사의 최근 랭크 솔로 매치 ID 목록 추출"""
        path = f"/lol/match/v5/matches/by-puuid/{puuid}/ids"
        params = {
            "queue": 420,  # 5v5 Ranked Solo Queue
            "start": start,
            "count": count
        }
        return await self._request(self.asia_host, path, params=params)

    async def get_match_detail(self, match_id: str) -> Dict[str, Any]:
        """매치 상세 결과 조회"""
        path = f"/lol/match/v5/matches/{match_id}"
        return await self._request(self.asia_host, path)

    async def get_match_timeline(self, match_id: str) -> Dict[str, Any]:
        """아이템 빌드 경로 및 스킬 업그레이드 히스토리 추출을 위한 매치 타임라인 조회"""
        path = f"/lol/match/v5/matches/{match_id}/timeline"
        return await self._request(self.asia_host, path)
