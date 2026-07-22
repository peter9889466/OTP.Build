import argparse
import asyncio
import os
import sys

# Windows 콘솔 유니코드 (cp949 인코딩 에러) 방지용 UTF-8 강제 활성화
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')
from app.services.seeder_client import SeederClient
from app.database import SessionLocal

# 파이썬 DDragon 챔피언 ID/키 기본 매핑 (필요시 추가)
# 파이썬 DDragon 챔피언 ID/키 기본 매핑 (인터넷 차단 시 백업 대체용)
DEFAULT_CHAMPION_NAME_TO_ID = {
    "Aatrox": 266, "Ahri": 103, "Akali": 84, "Alistar": 12, "Amumu": 32, "Anivia": 34, "Annie": 1,
    "Ashe": 22, "AurelionSol": 136, "Azir": 268, "Bard": 432, "Blitzcrank": 53, "Brand": 63, "Braum": 201,
    "Caitlyn": 51, "Camille": 164, "Cassiopeia": 69, "ChoGath": 31, "Corki": 42, "Darius": 122, "Diana": 131,
    "Draven": 119, "DrMundo": 36, "Ekko": 245, "Elise": 60, "Evelynn": 28, "Ezreal": 81, "Fiddlesticks": 9,
    "Fiora": 114, "Fizz": 105, "Galio": 3, "Gangplank": 41, "Garen": 86, "Gnar": 150, "Gragas": 79,
    "Graves": 104, "Hecarim": 120, "Heimerdinger": 74, "Illaoi": 420, "Irelia": 39, "Ivern": 427, "Janna": 40,
    "JarvanIV": 59, "Jax": 24, "Jayce": 126, "Jhin": 202, "Jinx": 222, "KaiSa": 145, "Kalista": 429,
    "Karma": 43, "Karthus": 30, "Kassadin": 38, "Katarina": 55, "Kayle": 10, "Kayn": 141, "Kennen": 85,
    "Khazix": 121, "Kindred": 203, "Kled": 240, "KogMaw": 96, "LeBlanc": 7, "LeeSin": 64, "Leona": 89,
    "Lissandra": 127, "Lucian": 236, "Lulu": 117, "Lux": 99, "Malphite": 54, "Malzahar": 90, "Maokai": 57,
    "MasterYi": 11, "MissFortune": 21, "MonkeyKing": 62, "Mordekaiser": 82, "Morgana": 25, "Nami": 267,
    "Nasus": 75, "Nautilus": 111, "Neeko": 518, "Nidalee": 76, "Nocturne": 56, "Nunu": 20, "Olaf": 2,
    "Orianna": 61, "Ornn": 516, "Pantheon": 80, "Poppy": 78, "Pyke": 555, "Qiyana": 246, "Quinn": 133,
    "Rakan": 497, "Rammus": 33, "RekSai": 421, "Renekton": 58, "Rengar": 107, "Riven": 92, "Rumble": 68,
    "Ryze": 13, "Samira": 360, "Sejuani": 113, "Senna": 235, "Sett": 875, "Shaco": 35, "Shen": 98,
    "Shyvana": 102, "Singed": 27, "Sion": 14, "Sivir": 15, "Skarner": 72, "Sona": 37, "Soraka": 16,
    "Swain": 50, "Sylas": 517, "Syndra": 134, "TahmKench": 223, "Taliyah": 163, "Talon": 91, "Taric": 44,
    "Teemo": 17, "Thresh": 412, "Tristana": 18, "Trundle": 48, "Tryndamere": 23, "TwistedFate": 4,
    "Twitch": 29, "Udyr": 77, "Urgot": 6, "Varus": 110, "Vayne": 67, "Veigar": 45, "VelKoz": 161,
    "Vex": 716, "Vi": 254, "Viego": 234, "Viktor": 112, "Vladimir": 8, "Volibear": 106, "Warwick": 19,
    "Xayah": 498, "Xerath": 101, "XinZhao": 5, "Yasuo": 157, "Yone": 777, "Yorick": 83, "Yuumi": 350,
    "Zac": 154, "Zed": 238, "Zeri": 221, "Ziggs": 115, "Zilean": 26, "Zoe": 142, "Zyra": 143
}

async def fetch_champion_name_to_id():
    import httpx
    default_mapping = DEFAULT_CHAMPION_NAME_TO_ID
    try:
        print("[정보] Riot Data Dragon을 통해 실시간 최신 챔피언 정보 동기화 중...")
        async with httpx.AsyncClient(timeout=10.0) as client:
            v_resp = await client.get("https://ddragon.leagueoflegends.com/api/versions.json")
            if v_resp.status_code != 200:
                print(f"[경고] Data Dragon 버전 조회 실패 (HTTP {v_resp.status_code}). 백업 데이터셋을 사용합니다.")
                return default_mapping
            versions = v_resp.json()
            latest_version = versions[0]
            
            champs_url = f"https://ddragon.leagueoflegends.com/cdn/{latest_version}/data/en_US/champion.json"
            c_resp = await client.get(champs_url)
            if c_resp.status_code != 200:
                print(f"[경고] 챔피언 JSON 데이터 획득 실패 (HTTP {c_resp.status_code}). 백업 데이터셋을 사용합니다.")
                return default_mapping
            
            data = c_resp.json().get("data", {})
            dynamic_mapping = {}
            for champ_key, champ_info in data.items():
                dynamic_mapping[champ_key] = int(champ_info["key"])
            
            print(f"[성공] Data Dragon 연동 성공 (버전 {latest_version}). 총 {len(dynamic_mapping)}개 챔피언 동적 로드 완료.")
            return dynamic_mapping
    except Exception as e:
        print(f"[경고] Data Dragon 로딩 실패 ({e}). 백업 데이터셋을 사용합니다.")
        return default_mapping

async def main():
    parser = argparse.ArgumentParser(description="OTP.build DB 초기 데이터 시더")
    parser.add_argument("--champion", type=str, default="Garen", help="수집할 챔피언 키 (예: Garen) 또는 전체 수집을 위해 'all' 입력")
    parser.add_argument("--limit", type=int, default=5, help="챔피언당 수집할 장인 수 (기본 5명)")
    parser.add_argument("--skip-scrape", action="store_true", help="크롤링 단계를 패스하고 로컬 JSON의 닉네임만 바로 적재")
    
    args = parser.parse_args()
    champion_key = args.champion
    
    # 실시간 DDragon 챔피언 매핑 로드
    champion_mapping = await fetch_champion_name_to_id()
    
    # "all"인 경우 전체 챔피언 리스트 획득, 그 외 단일 리스트 생성
    if champion_key.lower() == "all":
        target_champions = list(champion_mapping.keys())
    else:
        # 입력된 챔피언 영문명의 대소문자를 유연하게 대응 (예: garen -> Garen)
        matched_key = next((k for k in champion_mapping.keys() if k.lower() == champion_key.lower()), None)
        if not matched_key:
            print(f"[오류] 지원하지 않는 챔피언 키워드입니다: {champion_key}")
            sys.exit(1)
        target_champions = [matched_key]
        
    seeder = SeederClient()
    db = SessionLocal()
    
    try:
        for idx, champ in enumerate(target_champions, 1):
            print(f"\n==============================================")
            print(f">>> [{idx}/{len(target_champions)}] 챔피언 [{champ}] 크롤링 및 DB 주입 시작...")
            print(f"==============================================")
            champion_id = champion_mapping[champ]
            
            rankers = []
            
            if not args.skip_scrape:
                # 1단계: OP.GG 장인 닉네임 및 판수 긁어오기
                rankers = await seeder.scrape_opgg_rankers(champ, limit_per_champ=args.limit)
                if not rankers:
                    print(f"[알림] {champ} 크롤링 결과가 비어 있습니다. 로컬 캐시 사용을 시도합니다.")
                    rankers = await seeder.load_raw_ids_from_file(champ)
                else:
                    await seeder.save_raw_ids_to_file(champ, rankers)
            else:
                # 크롤링 생략 시 로컬에 저장되어 있던 캐시 로드
                rankers = await seeder.load_raw_ids_from_file(champ)
                
            if not rankers:
                print(f"[알림] {champ}에 대한 적재 대상 목록이 존재하지 않습니다. 다음 챔피언으로 넘어갑니다.")
                continue
                
            # 2단계: Riot API 동기화 실행
            print(f"[{champ}] 총 {len(rankers)}개 계정의 전적 수집 및 DB 주입 작업 시작...")
            for ranker in rankers:
                try:
                    await seeder.sync_summoner_and_matches(db, ranker, champion_id)
                except Exception as e:
                    print(f"[{champ}] 장인 {ranker.get('riot_id')} 주입 중 에러 발생 (건너뜀): {e}")
                    
            print(f"[{champ}] 시드 데이터 적재 완료!")
            
            # 마지막 챔피언이 아닐 때만 15초 대기
            if idx < len(target_champions):
                print(f"\n[안전 대기] 15초 동안 일시 대기합니다 (IP 차단 및 Rate Limit 예방)...")
                await asyncio.sleep(15)
                
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())

