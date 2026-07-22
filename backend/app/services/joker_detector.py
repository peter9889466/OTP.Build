import logging
from typing import Any, Dict, List
from app.models import Match

logger = logging.getLogger("joker_detector")

class JokerDetector:
    """
    OTP.build만의 차별화된 뉴메타(조커 픽) 감지 및 트롤 픽 필터링 알고리즘 구현
    """
    @staticmethod
    def detect_joker_build(
        champion_overall_lanes: Dict[str, int],
        summoner_champ_matches: List[Match],
        target_lane: str
    ) -> Dict[str, Any]:
        """
        조커 픽 및 트롤 픽 연속성 필터 검증 알고리즘
        
        Args:
            champion_overall_lanes (Dict[str, int]): 해당 챔피언이 플레이된 전체 포지션별 횟수 (예: {"JUNGLE": 95, "TOP": 3, "MIDDLE": 2})
            summoner_champ_matches (List[Match]): 특정 장인 소환사가 해당 챔피언으로 플레이한 전체 매치 이력 객체 목록
            target_lane (str): 검증 대상 포지션 (예: "TOP")
            
        Returns:
            Dict[str, Any]: {
                "is_joker": bool,
                "play_count": int,
                "win_rate": float,
                "verified_ratio": float,
                "reason": str
            }
        """
        # -------------------------------------------------------------
        # 1. 챔피언 메인 포지션 점유율 < 5% 검증 (비주류 뉴메타 감지)
        # -------------------------------------------------------------
        total_champion_plays = sum(champion_overall_lanes.values())
        if total_champion_plays == 0:
            return {
                "is_joker": False,
                "play_count": 0,
                "win_rate": 0.0,
                "verified_ratio": 0.0,
                "reason": "챔피언에 대한 전체 플레이 수집 데이터가 존재하지 않습니다."
            }
        
        target_lane_plays = champion_overall_lanes.get(target_lane, 0)
        lane_ratio = target_lane_plays / total_champion_plays
        
        if lane_ratio >= 0.05:
            return {
                "is_joker": False,
                "play_count": 0,
                "win_rate": 0.0,
                "verified_ratio": 0.0,
                "reason": f"해당 라인 점유율({lane_ratio:.2%})이 메인 스트림 기준(5% 이상)에 해당하므로 정석 빌드로 취급합니다."
            }

        # -------------------------------------------------------------
        # 2. 해당 장인 소환사의 해당 라인 누적 판수 (>= 30판) & 승률 (>= 55%) 검증
        # -------------------------------------------------------------
        target_lane_matches = [m for m in summoner_champ_matches if m.lane == target_lane]
        play_count = len(target_lane_matches)
        
        if play_count < 30:
            return {
                "is_joker": False,
                "play_count": play_count,
                "win_rate": 0.0,
                "verified_ratio": 0.0,
                "reason": f"해당 챔피언-라인 시즌 플레이 판수({play_count}판)가 검증 기준(30판 이상)에 미달합니다."
            }
            
        wins = sum(1 for m in target_lane_matches if m.win)
        win_rate = wins / play_count
        
        if win_rate < 0.55:
            return {
                "is_joker": False,
                "play_count": play_count,
                "win_rate": win_rate,
                "verified_ratio": 0.0,
                "reason": f"해당 챔피언-라인 승률({win_rate:.2%})이 최소 실전 검증 승률(55% 이상)에 미달합니다."
            }

        # -------------------------------------------------------------
        # 3. 트롤 픽 필터링 (최근 10게임 윈도우 내 해당 특이 라인 7게임 이상 연속성 검증)
        # -------------------------------------------------------------
        # 매치들을 경기 생성 시간(game_creation) 기준 내림차순(최신순) 정렬
        sorted_matches = sorted(summoner_champ_matches, key=lambda x: x.game_creation, reverse=True)
        recent_10_matches = sorted_matches[:10]
        recent_lane_plays = sum(1 for m in recent_10_matches if m.lane == target_lane)
        verified_ratio = recent_lane_plays / len(recent_10_matches) if recent_10_matches else 0.0
        
        if recent_lane_plays < 7:
            return {
                "is_joker": False,
                "play_count": play_count,
                "win_rate": win_rate,
                "verified_ratio": verified_ratio,
                "reason": f"최근 10경기 중 해당 라인 플레이 횟수({recent_lane_plays}회)가 연속성 검증 기준(7회 이상)을 만족하지 못해 데이터가 오염되었을 가능성이 있습니다."
            }

        # 모든 검증 통과 -> 조커/뉴메타 빌드로 판정
        logger.info(f"뉴메타 장인 빌드 감지 성공: 챔피언 ID {summoner_champ_matches[0].champion_id if summoner_champ_matches else 'Unknown'} - 라인 {target_lane} (판수: {play_count}, 승률: {win_rate:.2%})")
        return {
            "is_joker": True,
            "play_count": play_count,
            "win_rate": win_rate,
            "verified_ratio": verified_ratio,
            "reason": "모든 조커 빌드 요건 및 연속성 트롤 필터를 통과하여 검증된 뉴메타 빌드로 확정합니다."
        }
