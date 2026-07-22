import pytest
from app.services.joker_detector import JokerDetector
from app.models import Match

def test_detect_joker_build_success():
    """모든 조건(점유율 < 5%, 30판 이상, 승률 >= 55%, 최근 10전 중 7전 이상)을 충족하는 정상 조커 빌드 케이스"""
    # 1. 챔피언 글로벌 라인 통계 (TOP 라인은 2%로 비주류)
    champion_overall_lanes = {"JUNGLE": 98, "TOP": 2}

    # 2. 해당 소환사의 35판 매치 이력 생성 (승률: 20/35 = 57.1% >= 55%)
    summoner_champ_matches = []
    for i in range(35):
        summoner_champ_matches.append(
            Match(
                match_id=f"KR_SUCCESS_{i}",
                summoner_id="test_otp_user",
                champion_id=427,  # 아이번
                lane="TOP",
                game_creation=1000 + i,
                win=(i < 20)  # 20승 15패
            )
        )
    
    result = JokerDetector.detect_joker_build(
        champion_overall_lanes=champion_overall_lanes,
        summoner_champ_matches=summoner_champ_matches,
        target_lane="TOP"
    )

    assert result["is_joker"] is True
    assert result["play_count"] == 35
    assert result["win_rate"] == 20 / 35
    assert result["verified_ratio"] == 1.0

def test_detect_joker_build_fail_by_lane_ratio():
    """라인 점유율이 5% 이상(10%)인 정석 빌드로 취급되어 실패하는 케이스"""
    champion_overall_lanes = {"JUNGLE": 90, "TOP": 10}
    summoner_champ_matches = [
        Match(match_id=f"KR_FAIL_RATIO_{i}", summoner_id="user", champion_id=427, lane="TOP", game_creation=1000+i, win=True)
        for i in range(35)
    ]
    
    result = JokerDetector.detect_joker_build(
        champion_overall_lanes=champion_overall_lanes,
        summoner_champ_matches=summoner_champ_matches,
        target_lane="TOP"
    )
    assert result["is_joker"] is False
    assert len(result["reason"]) > 0

def test_detect_joker_build_fail_by_low_play_count():
    """누적 판수가 최소 하한선인 30판 미만(25판)이어서 실패하는 케이스"""
    champion_overall_lanes = {"JUNGLE": 98, "TOP": 2}
    summoner_champ_matches = [
        Match(match_id=f"KR_FAIL_COUNT_{i}", summoner_id="user", champion_id=427, lane="TOP", game_creation=1000+i, win=True)
        for i in range(25)
    ]
    
    result = JokerDetector.detect_joker_build(
        champion_overall_lanes=champion_overall_lanes,
        summoner_champ_matches=summoner_champ_matches,
        target_lane="TOP"
    )
    assert result["is_joker"] is False
    assert len(result["reason"]) > 0

def test_detect_joker_build_fail_by_low_win_rate():
    """판수는 채웠으나 승률이 55% 미만(50%)이어서 실패하는 케이스"""
    champion_overall_lanes = {"JUNGLE": 98, "TOP": 2}
    summoner_champ_matches = [
        Match(match_id=f"KR_FAIL_WIN_{i}", summoner_id="user", champion_id=427, lane="TOP", game_creation=1000+i, win=(i < 15))
        for i in range(30)  # 30판 중 15승 15패
    ]
    
    result = JokerDetector.detect_joker_build(
        champion_overall_lanes=champion_overall_lanes,
        summoner_champ_matches=summoner_champ_matches,
        target_lane="TOP"
    )
    assert result["is_joker"] is False
    assert len(result["reason"]) > 0

def test_detect_joker_build_fail_by_troll_filter():
    """과거 판수는 채웠지만, 최근 10게임 윈도우 중 5게임만 특이 라인을 플레이하여 연속성 조건(70% 미만) 미달로 실패하는 케이스"""
    champion_overall_lanes = {"JUNGLE": 98, "TOP": 2}
    summoner_champ_matches = []
    
    # 1. 과거 30판은 TOP으로 플레이
    for i in range(30):
        summoner_champ_matches.append(
            Match(match_id=f"KR_OLD_{i}", summoner_id="user", champion_id=427, lane="TOP", game_creation=1000+i, win=True)
        )
    # 2. 최근 10판 중 5판은 JUNGLE, 5판은 TOP으로 플레이 (연속성 5/10 = 50% < 70%)
    for i in range(10):
        lane = "JUNGLE" if i < 5 else "TOP"
        summoner_champ_matches.append(
            Match(match_id=f"KR_RECENT_{i}", summoner_id="user", champion_id=427, lane=lane, game_creation=2000+i, win=True)
        )
        
    result = JokerDetector.detect_joker_build(
        champion_overall_lanes=champion_overall_lanes,
        summoner_champ_matches=summoner_champ_matches,
        target_lane="TOP"
    )
    assert result["is_joker"] is False
    assert len(result["reason"]) > 0

