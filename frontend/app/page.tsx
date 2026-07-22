"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CHAMPION_MAP } from "@/app/utils/champion";

interface SummonerRank {
  id: number;
  summoner_name: string;
  riot_id: string;
  summoner_id: string;
  tier: string;
  rank: string;
  lp: number;
  win_rate: number;
  most_champion_id: number;
  most_ratio: number;
  lane: string;
  mastery_score: number;
  mastery_grade: string;
  is_otp: boolean;
  most_champion_play_count: number;
}

// 한글 자음/초성 추출 헬퍼 함수
const getChosung = (str: string) => {
  const cho = ["ㄱ","ㄲ","ㄴ","ㄷ","ㄸ","ㄹ","ㅁ","ㅂ","ㅃ","ㅅ","ㅆ","ㅇ","ㅈ","ㅉ","ㅊ","ㅋ","ㅌ","ㅍ","ㅎ"];
  let result = "";
  for (let i = 0; i < str.length; i++) {
    const code = str.charCodeAt(i) - 44032;
    if (code > -1 && code < 11172) {
      result += cho[Math.floor(code / 588)];
    } else {
      result += str.charAt(i);
    }
  }
  return result;
};

export default function HomePage() {
  const router = useRouter();
  const [selectedChampionId, setSelectedChampionId] = useState<number>(86); // 기본값: 가렌
  const [champSearchQuery, setChampSearchQuery] = useState("");
  const [rankings, setRankings] = useState<SummonerRank[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  // 1. 선택된 챔피언 변경 시 장인 랭킹 로드
  useEffect(() => {
    async function loadRankings() {
      if (!selectedChampionId) return;
      setLoading(true);
      try {
        const res = await fetch(`http://127.0.0.1:9000/api/champion/${selectedChampionId}/rankers`);
        if (res.ok) {
          const data = await res.json();
          setRankings(data);
        }
      } catch (err) {
        console.error("랭킹 로드 중 오류 발생:", err);
      } finally {
        setLoading(false);
      }
    }
    loadRankings();
  }, [selectedChampionId]);

  // 2. 통합 검색 자동완성 핸들링
  useEffect(() => {
    if (searchQuery.trim().length === 0) {
      setSearchResults([]);
      return;
    }

    const delayDebounce = setTimeout(async () => {
      try {
        const res = await fetch(`http://127.0.0.1:9000/api/search/autocomplete?q=${searchQuery}`);
        if (res.ok) {
          const data = await res.json();
          setSearchResults(data);
        }
      } catch (err) {
        console.error("자동완성 조회 실패:", err);
      }
    }, 300);

    return () => clearTimeout(delayDebounce);
  }, [searchQuery]);

  const handleSearchResultClick = (item: any) => {
    // 검색창 클릭 시 해당 장인의 고유 빌드로 바로 가기
    router.push(`/${item.most_champion_id}?summoner_id=${item.summoner_id}`);
    setSearchQuery("");
    setSearchResults([]);
  };

  const getChampMeta = (champId: number) => {
    return CHAMPION_MAP[champId] || { name: `챔피언 #${champId}`, key: "Unknown" };
  };

  // 챔피언 사전 맵 정보 리스트 정렬
  const championList = Object.entries(CHAMPION_MAP).map(([id, val]) => ({
    id: parseInt(id),
    name: val.name,
    key: val.key
  })).sort((a, b) => a.name.localeCompare(b.name, "ko"));

  // 챔피언 초성/한글 검색 필터링
  const filteredChampions = championList.filter(c => {
    const query = champSearchQuery.trim().toLowerCase();
    if (!query) return true;
    const nameLower = c.name.toLowerCase();
    const chosung = getChosung(c.name);
    return nameLower.includes(query) || chosung.includes(query);
  });

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "var(--color-ink)", display: "flex", flexDirection: "column" }}>
      {/* 1. 상단 바 헤더 */}
      <header style={{
        backgroundColor: "rgba(15, 20, 24, 0.95)",
        borderBottom: "1px solid var(--color-slate-panel)",
        position: "sticky",
        top: 0,
        zIndex: 50,
        width: "100%"
      }}>
        <div style={{
          maxWidth: "1200px",
          margin: "0 auto",
          padding: "1rem 2rem",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          width: "100%"
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "2rem" }}>
            <Link href="/" style={{
              fontSize: "1.75rem",
              fontWeight: 900,
              letterSpacing: "-2%",
              color: "var(--color-bone)"
            }}>
              OTP<span style={{ color: "var(--color-brass)" }}>.build</span>
            </Link>
          </div>

          {/* 스마트 검색창 */}
          <div style={{ position: "relative", width: "320px" }}>
            <input
              type="text"
              placeholder="장인 닉네임 검색..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                width: "100%",
                backgroundColor: "var(--color-slate-panel)",
                border: "1px solid var(--color-muted-steel)",
                borderRadius: "6px",
                padding: "0.6rem 1rem",
                color: "var(--color-bone)",
                fontSize: "0.9rem",
                fontFamily: "var(--font-display)"
              }}
            />
            {searchResults.length > 0 && (
              <div style={{
                position: "absolute",
                top: "100%",
                left: 0,
                width: "100%",
                backgroundColor: "var(--color-slate-panel)",
                border: "1px solid var(--color-muted-steel)",
                borderRadius: "0 0 6px 6px",
                marginTop: "4px",
                overflow: "hidden",
                zIndex: 100,
                boxShadow: "0 4px 20px rgba(0,0,0,0.5)"
              }}>
                {searchResults.map((item, idx) => (
                  <div
                    key={idx}
                    onClick={() => handleSearchResultClick(item)}
                    style={{
                      padding: "0.8rem 1rem",
                      cursor: "pointer",
                      borderBottom: idx === searchResults.length - 1 ? "none" : "1px solid rgba(255,255,255,0.05)",
                      transition: "background 0.2s",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center"
                    }}
                    onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "rgba(255,255,255,0.05)"}
                    onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "0.85rem" }}>{item.name}</div>
                      <div style={{ fontSize: "0.75rem", color: "var(--color-muted-steel)" }}>{item.riot_id}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </header>

      {/* 2. 메인 컨텐츠 영역 */}
      <main style={{ flex: 1, padding: "3rem 2rem", maxWidth: "1200px", width: "100%", margin: "0 auto", display: "flex", flexDirection: "column" }}>
        
        {/* 챔피언 검색 및 그리드 패널 */}
        <section style={{ marginBottom: "2rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <h2 style={{ fontSize: "1.25rem", fontWeight: 900 }}>전체 챔피언 장인 찾기</h2>
            
            {/* 챔피언 리스트 검색창 */}
            <input
              type="text"
              placeholder="챔피언 검색 (예: ㄱㄹ, 가렌)..."
              value={champSearchQuery}
              onChange={(e) => setChampSearchQuery(e.target.value)}
              style={{
                width: "250px",
                backgroundColor: "var(--color-slate-panel)",
                border: "1px solid rgba(255,255,255,0.1)",
                borderRadius: "4px",
                padding: "0.4rem 0.8rem",
                color: "var(--color-bone)",
                fontSize: "0.85rem",
                fontFamily: "var(--font-display)"
              }}
            />
          </div>

          {/* 격자형 챔피언 보드 */}
          <div style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(76px, 1fr))",
            gap: "0.75rem",
            maxHeight: "230px",
            overflowY: "auto",
            padding: "1rem",
            backgroundColor: "rgba(0,0,0,0.15)",
            borderRadius: "8px",
            border: "1px solid rgba(255,255,255,0.03)"
          }}>
            {filteredChampions.map(c => (
              <button
                key={c.id}
                onClick={() => setSelectedChampionId(c.id)}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: "0.4rem",
                  transition: "all 0.15s",
                  opacity: selectedChampionId === c.id ? 1 : 0.55
                }}
              >
                <img
                  src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/champion/${c.key}.png`}
                  alt={c.name}
                  style={{
                    width: "44px",
                    height: "44px",
                    borderRadius: "8px",
                    border: selectedChampionId === c.id ? "2px solid var(--color-brass)" : "1px solid rgba(255,255,255,0.1)",
                    boxShadow: selectedChampionId === c.id ? "0 0 10px rgba(201, 162, 39, 0.4)" : "none"
                  }}
                />
                <span style={{
                  fontSize: "0.75rem",
                  color: selectedChampionId === c.id ? "var(--color-brass)" : "var(--color-bone)",
                  fontWeight: selectedChampionId === c.id ? 900 : 500,
                  textAlign: "center",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                  width: "100%"
                }}>{c.name}</span>
              </button>
            ))}
          </div>
        </section>

        {/* 선택된 챔피언 장인 랭킹 타이틀 */}
        <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "1.5rem" }}>
          {CHAMPION_MAP[selectedChampionId] && (
            <img
              src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/champion/${CHAMPION_MAP[selectedChampionId]?.key}.png`}
              alt="선택된 챔피언"
              style={{ width: "36px", height: "36px", borderRadius: "50%", border: "1px solid var(--color-brass)" }}
            />
          )}
          <h3 style={{ fontSize: "1.5rem", fontWeight: 900 }}>
            {CHAMPION_MAP[selectedChampionId]?.name} 대표 장인 랭킹
          </h3>
        </div>

        {/* 로딩 표시 */}
        {loading && (
          <div style={{
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            padding: "5rem",
            color: "var(--color-muted-steel)",
            fontFamily: "var(--font-data)",
            fontSize: "1.1rem"
          }}>
            [DECODING RANKERS DATA...]
          </div>
        )}

        {/* 장인 부재 경고 */}
        {!loading && rankings.length === 0 && (
          <div style={{
            padding: "5rem",
            textAlign: "center",
            backgroundColor: "var(--color-slate-panel)",
            borderRadius: "8px",
            border: "1px solid rgba(255,255,255,0.05)"
          }}>
            <p style={{ color: "var(--color-muted-steel)", fontSize: "1.1rem", fontWeight: 700 }}>
              해당 챔피언의 대표 장인(다이아 2 이상, 숙련 100판 이상)의 통계가 수집되지 않았습니다.
            </p>
          </div>
        )}

        {/* 장인 테이블 목록 */}
        {!loading && rankings.length > 0 && (
          <div style={{
            backgroundColor: "var(--color-slate-panel)",
            borderRadius: "8px",
            border: "1px solid rgba(255, 255, 255, 0.05)",
            overflowX: "auto"
          }}>
            <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
              <thead>
                <tr style={{
                  borderBottom: "1px solid rgba(255,255,255,0.08)",
                  color: "var(--color-muted-steel)",
                  fontSize: "0.85rem",
                  fontWeight: 700
                }}>
                  <th style={{ padding: "1.2rem 1.5rem" }}>순위</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>소환사 (Riot ID)</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>티어 (LP)</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>장인 점수</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>등급</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>주 라인</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>OP.GG 판수</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>최근 승률</th>
                  <th style={{ padding: "1.2rem 1.5rem" }}>분류</th>
                </tr>
              </thead>
              <tbody>
                {rankings.map((ranker, idx) => (
                  <tr
                    key={ranker.id}
                    onClick={() => router.push(`/${selectedChampionId}?summoner_id=${ranker.summoner_id}`)}
                    style={{
                      borderBottom: "1px solid rgba(255,255,255,0.03)",
                      cursor: "pointer",
                      fontSize: "0.9rem",
                      transition: "background 0.15s"
                    }}
                    onMouseEnter={(e) => e.currentTarget.style.backgroundColor = "rgba(255,255,255,0.025)"}
                    onMouseLeave={(e) => e.currentTarget.style.backgroundColor = "transparent"}
                  >
                    <td style={{ padding: "1.2rem 1.5rem", fontWeight: 900, color: "var(--color-brass)" }}>
                      #{idx + 1}
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem" }}>
                      <span style={{ fontWeight: 800, color: "var(--color-bone)" }}>{ranker.summoner_name}</span>
                      <span style={{ color: "var(--color-muted-steel)", fontSize: "0.8rem", marginLeft: "4px" }}>
                        #{ranker.riot_id.split("#")[1] || "KR1"}
                      </span>
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem", fontWeight: 700 }}>
                      {ranker.tier} {ranker.rank}
                      <span style={{ fontSize: "0.75rem", color: "var(--color-muted-steel)", marginLeft: "4px" }}>
                        ({ranker.lp} LP)
                      </span>
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem", fontWeight: 900, color: "var(--color-brass)" }}>
                      {ranker.mastery_score}점
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem" }}>
                      <span style={{
                        padding: "0.2rem 0.5rem",
                        borderRadius: "4px",
                        fontSize: "0.75rem",
                        fontWeight: 900,
                        backgroundColor: ranker.mastery_grade === "SS" || ranker.mastery_grade === "SSS" ? "rgba(201,162,39,0.15)" : "rgba(255,255,255,0.05)",
                        color: ranker.mastery_grade === "SS" || ranker.mastery_grade === "SSS" ? "var(--color-brass)" : "var(--color-bone)"
                      }}>
                        {ranker.mastery_grade}
                      </span>
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem" }}>
                      <span style={{
                        backgroundColor: "rgba(255,255,255,0.05)",
                        padding: "0.25rem 0.5rem",
                        borderRadius: "4px",
                        fontSize: "0.75rem",
                        fontWeight: 700
                      }}>
                        {ranker.lane === "UTILITY" ? "SUPPORT" : ranker.lane}
                      </span>
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem", fontFamily: "var(--font-data)" }}>
                      {ranker.most_champion_play_count}판
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem", fontWeight: 700, color: ranker.win_rate >= 0.55 ? "#ff4785" : "var(--color-bone)" }}>
                      {Math.round(ranker.win_rate * 100)}%
                    </td>
                    <td style={{ padding: "1.2rem 1.5rem" }}>
                      {ranker.is_otp ? (
                        <span style={{
                          backgroundColor: "rgba(201, 162, 39, 0.1)",
                          color: "var(--color-brass)",
                          border: "1px solid var(--color-brass)",
                          padding: "0.15rem 0.4rem",
                          borderRadius: "3px",
                          fontSize: "0.7rem",
                          fontWeight: 900
                        }}>OTP</span>
                      ) : (
                        <span style={{ color: "var(--color-muted-steel)", fontSize: "0.75rem" }}>일반</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}
