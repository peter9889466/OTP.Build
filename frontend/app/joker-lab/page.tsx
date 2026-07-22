"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { CHAMPION_MAP } from "@/app/utils/champion";

interface JokerItem {
  summoner_name: string;
  riot_id: string;
  tier: string;
  champion_id: number;
  lane: string;
  play_count: number;
  win_rate: number;
  verified_ratio: number;
}

export default function JokerLabPage() {
  const [jokers, setJokers] = useState<JokerItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadJokers() {
      try {
        const res = await fetch("http://127.0.0.1:9000/api/joker-lab");
        if (res.ok) {
          const data = await res.json();
          setJokers(data);
        }
      } catch (err) {
        console.error("조커 빌드 로드 실패:", err);
      } finally {
        setLoading(false);
      }
    }
    loadJokers();
  }, []);



  const getChampMeta = (champId: number) => {
    return CHAMPION_MAP[champId] || { name: `챔피언 #${champId}`, key: "Unknown" };
  };

  return (
    <div style={{
      minHeight: "100vh",
      backgroundColor: "var(--color-ink)",
      position: "relative",
      display: "flex",
      flexDirection: "column"
    }}>
      {/* 연구소 전용 Cyan 10% 반투명 마스크 레이어 */}
      <div style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: "100%",
        height: "100%",
        backgroundColor: "rgba(63, 209, 198, 0.03)",
        pointerEvents: "none",
        zIndex: 1
      }} />

      {/* 1. 상단 바 헤더 */}
      <header style={{
        backgroundColor: "rgba(15, 20, 24, 0.85)",
        borderBottom: "1px solid rgba(63, 209, 198, 0.2)",
        padding: "1rem 2rem",
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        position: "relative",
        zIndex: 10
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
          <Link href="/" style={{ fontSize: "1.5rem", fontWeight: 900, color: "var(--color-bone)" }}>
            OTP<span style={{ color: "var(--color-brass)" }}>.build</span>
          </Link>
          <span style={{
            color: "var(--color-cyan)",
            fontSize: "0.8rem",
            fontWeight: 700,
            border: "1px solid var(--color-cyan)",
            padding: "0.2rem 0.5rem",
            borderRadius: "3px"
          }}>
            RESEARCH LAB
          </span>
        </div>
        
        <Link href="/" style={{
          fontSize: "0.85rem",
          color: "var(--color-bone)",
          textDecoration: "underline"
        }}>
          정석 랭킹으로 돌아가기
        </Link>
      </header>

      {/* 2. 본문 컨텐츠 */}
      <main style={{
        flex: 1,
        maxWidth: "1200px",
        width: "100%",
        margin: "0 auto",
        padding: "3rem 2rem",
        position: "relative",
        zIndex: 10
      }}>
        
        <div style={{ marginBottom: "3rem" }}>
          <h1 style={{
            fontSize: "2.5rem",
            fontWeight: 900,
            color: "var(--color-cyan)",
            marginBottom: "0.5rem"
          }}>
            뉴메타 연구소 (Joker Pick Lab)
          </h1>
          <p style={{ color: "var(--color-muted-steel)", fontSize: "1.05rem" }}>
            특정 챔피언의 전체 라인 점유율 5% 미만인 비주류 포지션 중에서, 
            천상계(다이아 2+) 장인들이 55% 이상의 고승률을 검증해낸 변칙 빌드를 탐색합니다.
          </p>
        </div>

        {loading ? (
          <div style={{
            textAlign: "center",
            padding: "5rem",
            color: "var(--color-cyan)",
            fontFamily: "var(--font-data)"
          }}>
            [ANALYZING OFF-META EXPERIMENTAL SAMPLES...]
          </div>
        ) : jokers.length === 0 ? (
          <div style={{
            padding: "5rem",
            textAlign: "center",
            backgroundColor: "var(--color-slate-panel)",
            borderRadius: "8px",
            border: "1px solid rgba(63, 209, 198, 0.2)"
          }}>
            <p style={{ color: "var(--color-muted-steel)", fontSize: "1.1rem" }}>
              현재 뉴메타 알고리즘의 3대 검증 기준(30판 이상, 승률 55% 이상, 최근 10게임 중 7게임 연속성)을 충족하는 조커 빌드가 감지되지 않았습니다.
            </p>
          </div>
        ) : (
          <div style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(350px, 1fr))",
            gap: "2.5rem"
          }}>
            {jokers.map((joker, idx) => {
              const champMeta = getChampMeta(joker.champion_id);
              return (
                <div
                  key={idx}
                  className="animate-joker-glow"
                  style={{
                    backgroundColor: "var(--color-slate-panel)",
                    border: "1px solid rgba(63, 209, 198, 0.3)",
                    borderRadius: "8px",
                    padding: "1.75rem",
                    display: "flex",
                    flexDirection: "column",
                    gap: "1.5rem",
                    transition: "transform 0.2s"
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.transform = "translateY(-4px)";
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.transform = "none";
                  }}
                >
                  {/* 카드 상단: 챔피언 및 소환사 정보 */}
                  <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
                    <img
                      src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/champion/${champMeta.key}.png`}
                      alt={champMeta.name}
                      style={{
                        width: "52px",
                        height: "52px",
                        borderRadius: "8px",
                        border: "2px solid var(--color-cyan)"
                      }}
                    />
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                        <span style={{ fontSize: "1.2rem", fontWeight: 900 }}>{champMeta.name}</span>
                        <span style={{
                          fontSize: "0.75rem",
                          backgroundColor: "rgba(63, 209, 198, 0.15)",
                          color: "var(--color-cyan)",
                          padding: "0.1rem 0.3rem",
                          borderRadius: "3px",
                          fontWeight: 700
                        }}>
                          {joker.lane === "UTILITY" ? "SUPPORT" : joker.lane}
                        </span>
                      </div>
                      <div style={{ fontSize: "0.85rem", color: "var(--color-muted-steel)" }}>
                        장인: {joker.riot_id} ({joker.tier})
                      </div>
                    </div>
                  </div>

                  {/* 검증 수치 명세 배지 (투명한 UX 원칙) */}
                  <div style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.5rem",
                    backgroundColor: "rgba(15, 20, 24, 0.5)",
                    padding: "1rem",
                    borderRadius: "6px",
                    border: "1px solid rgba(63, 209, 198, 0.1)"
                  }}>
                    <div style={{
                      fontSize: "0.75rem",
                      color: "var(--color-cyan)",
                      fontWeight: 700,
                      letterSpacing: "0.5px",
                      textTransform: "uppercase"
                    }}>
                      실험실 검증 명세 (Verification Seal)
                    </div>
                    
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.8rem" }}>
                      <span style={{ color: "var(--color-muted-steel)" }}>시즌 누적 판수</span>
                      <span style={{ fontFamily: "var(--font-data)", fontWeight: 700 }}>
                        {joker.play_count}판 (기준: 30판 이상)
                      </span>
                    </div>

                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.8rem" }}>
                      <span style={{ color: "var(--color-muted-steel)" }}>시즌 승률</span>
                      <span style={{ fontFamily: "var(--font-data)", fontWeight: 700, color: "var(--color-cyan)" }}>
                        {(joker.win_rate * 100).toFixed(1)}% (기준: 55% 이상)
                      </span>
                    </div>

                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.8rem" }}>
                      <span style={{ color: "var(--color-muted-steel)" }}>최근 10전 연속성</span>
                      <span style={{ fontFamily: "var(--font-data)", fontWeight: 700 }}>
                        {(joker.verified_ratio * 100).toFixed(0)}% (기준: 70% 이상)
                      </span>
                    </div>
                  </div>

                  {/* 상세 뷰 바로가기 */}
                  <Link
                    href={`/${joker.champion_id}?lane=${joker.lane}`}
                    style={{
                      width: "100%",
                      backgroundColor: "rgba(63, 209, 198, 0.1)",
                      color: "var(--color-cyan)",
                      border: "1px solid rgba(63, 209, 198, 0.2)",
                      borderRadius: "6px",
                      padding: "0.6rem",
                      textAlign: "center",
                      fontSize: "0.85rem",
                      fontWeight: 700,
                      transition: "all 0.2s"
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = "var(--color-cyan)";
                      e.currentTarget.style.color = "var(--color-ink)";
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = "rgba(63, 209, 198, 0.1)";
                      e.currentTarget.style.color = "var(--color-cyan)";
                    }}
                  >
                    뉴메타 빌드 연구 리포트 보기
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
