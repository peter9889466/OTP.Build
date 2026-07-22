"use client";

import { useState, useEffect } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import { CHAMPION_MAP } from "@/app/utils/champion";

// 스펠 이미지 맵
const SPELL_MAP: Record<number, string> = {
  4: "SummonerFlash",
  12: "SummonerTeleport",
  11: "SummonerSmite",
  14: "SummonerIgnite",
  3: "SummonerExhaust",
  7: "SummonerHeal",
  1: "SummonerCleanse",
  21: "SummonerBarrier"
};

export default function ChampionPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  
  const championId = parseInt(params.champion as string);
  const summonerId = searchParams.get("summoner_id") || ""; // 장인 고유 ID (puuid)
  
  const [details, setDetails] = useState<any>(null);
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [copyButtonText, setCopyButtonText] = useState("인게임 룬 복사하기");
  const [loading, setLoading] = useState(true);

  // 룬 및 스킬 동적 에셋 상태
  const [runeMap, setRuneMap] = useState<Record<number, { name: string; icon: string }>>({});
  const [skillIcons, setSkillIcons] = useState<Record<string, string>>({});

  const champMeta = CHAMPION_MAP[championId] || { name: `챔피언 #${championId}`, key: "Unknown" };

  // 1. 상세 빌드 로드 (장인 1인 전용 빌드 API 호출 우선)
  useEffect(() => {
    if (isNaN(championId) || !championId) return;
    async function loadDetails() {
      setLoading(true);
      try {
        let url = "";
        if (summonerId) {
          url = `http://127.0.0.1:9000/api/summoner/${summonerId}/build?champion_id=${championId}`;
        } else {
          url = `http://127.0.0.1:9000/api/champion/${championId}`;
        }

        const res = await fetch(url);
        if (res.ok) {
          const data = await res.json();
          setDetails(data);
        }
      } catch (err) {
        console.error("빌드 상세 데이터 획득 실패:", err);
      } finally {
        setLoading(false);
      }
    }
    loadDetails();
  }, [championId, summonerId]);

  // 2. 동적 룬 이미지 매핑 테이블 로드
  useEffect(() => {
    async function fetchRuneData() {
      try {
        const res = await fetch("https://ddragon.leagueoflegends.com/cdn/14.12.1/data/ko_KR/runesReforged.json");
        if (res.ok) {
          const data = await res.json();
          const tempMap: Record<number, { name: string; icon: string }> = {};
          
          data.forEach((style: any) => {
            tempMap[style.id] = { name: style.name, icon: style.icon };
            style.slots.forEach((slot: any) => {
              slot.runes.forEach((rune: any) => {
                tempMap[rune.id] = { name: rune.name, icon: rune.icon };
              });
            });
          });
          setRuneMap(tempMap);
        }
      } catch (err) {
        console.error("룬 정보 로드 실패:", err);
      }
    }
    fetchRuneData();
  }, []);

  // 3. 동적 스킬 이미지 명세 로드
  useEffect(() => {
    if (champMeta.key === "Unknown") return;
    async function fetchSkillData() {
      try {
        const res = await fetch(`https://ddragon.leagueoflegends.com/cdn/14.12.1/data/ko_KR/champion/${champMeta.key}.json`);
        if (res.ok) {
          const json = await res.json();
          const champData = json.data[champMeta.key];
          const spells = champData.spells;
          
          setSkillIcons({
            "Q": spells[0].image.full,
            "W": spells[1].image.full,
            "E": spells[2].image.full,
            "R": spells[3].image.full
          });
        }
      } catch (err) {
        console.error("스킬 정보 로드 실패:", err);
      }
    }
    fetchSkillData();
  }, [champMeta.key]);

  // 4. 북마크 초기 상태 점검
  useEffect(() => {
    const bookmarks = JSON.parse(localStorage.getItem("otp_bookmarks") || "[]");
    setIsBookmarked(bookmarks.includes(championId));
  }, [championId]);

  const toggleBookmark = () => {
    const bookmarks = JSON.parse(localStorage.getItem("otp_bookmarks") || "[]");
    let updated;
    if (bookmarks.includes(championId)) {
      updated = bookmarks.filter((id: number) => id !== championId);
      setIsBookmarked(false);
    } else {
      updated = [...bookmarks, championId];
      setIsBookmarked(true);
    }
    localStorage.setItem("otp_bookmarks", JSON.stringify(updated));
  };

  const handleCopyRunes = () => {
    if (!details || !details.runes) return;
    
    const runeText = `Primary: ${details.runes.primary_style} / Sub: ${details.runes.sub_style} / Selections: ${details.runes.selections.join(",")}`;
    navigator.clipboard.writeText(runeText).then(() => {
      setCopyButtonText("복사 완료!");
      setTimeout(() => {
        setCopyButtonText("인게임 룬 복사하기");
      }, 1500);
    });
  };

  // 프리미엄 스킬 마스터 순서 비주얼 렌더러
  const renderSkillPath = (order: number[]) => {
    if (!order || order.length === 0) {
      return <div style={{ color: "var(--color-muted-steel)", fontSize: "0.85rem" }}>[분석 매치 데이터 없음]</div>;
    }
    const mapping = ["", "Q", "W", "E", "R"];
    
    return (
      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0.6rem", padding: "0.25rem 0" }}>
        {order.map((s, idx) => {
          const key = mapping[s];
          const iconFile = skillIcons[key];
          return (
            <div key={idx} style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
              <div style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                position: "relative"
              }}>
                {iconFile ? (
                  <img
                    src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/spell/${iconFile}`}
                    alt={key}
                    title={key}
                    style={{
                      width: "32px",
                      height: "32px",
                      borderRadius: "50%",
                      border: "2px solid rgba(255,255,255,0.15)",
                      boxShadow: "0 2px 6px rgba(0,0,0,0.4)"
                    }}
                  />
                ) : (
                  <div style={{
                    width: "32px",
                    height: "32px",
                    borderRadius: "50%",
                    backgroundColor: "var(--color-slate-panel)",
                    display: "flex",
                    justifyContent: "center",
                    alignItems: "center",
                    fontSize: "0.85rem",
                    fontWeight: 900,
                    border: "1px solid rgba(255,255,255,0.15)"
                  }}>{key}</div>
                )}
                <span style={{ fontSize: "0.65rem", color: "var(--color-muted-steel)", marginTop: "4px", fontWeight: 700 }}>
                  {idx + 1}
                </span>
              </div>
              {idx < order.length - 1 && (
                <span style={{ color: "var(--color-muted-steel)", fontSize: "0.8rem", fontWeight: 700 }}>
                  ➔
                </span>
              )}
            </div>
          );
        })}
      </div>
    );
  };

  const getSpellKey = (spellId: number) => {
    return SPELL_MAP[spellId] || "SummonerHaste";
  };

  if (loading) {
    return (
      <div style={{
        minHeight: "100vh",
        backgroundColor: "var(--color-ink)",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        color: "var(--color-muted-steel)",
        fontFamily: "var(--font-data)",
        fontSize: "1.1rem"
      }}>
        [DECODING IN-GAME MATCH STATISTICS...]
      </div>
    );
  }

  if (!details) {
    return (
      <div style={{
        minHeight: "100vh",
        backgroundColor: "var(--color-ink)",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        color: "var(--color-muted-steel)",
        fontFamily: "var(--font-data)",
        fontSize: "1.1rem"
      }}>
        [NO MATCH STATISTICS FOUND FOR THIS CHAMPION/SUMMONER]
      </div>
    );
  }

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "var(--color-ink)", position: "relative", paddingBottom: "5rem" }}>
      {/* 챔피언 배경 스플래시 */}
      {champMeta.key !== "Unknown" && (
        <div style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "400px",
          backgroundImage: `linear-gradient(to bottom, rgba(15, 20, 24, 0.4) 0%, var(--color-ink) 100%), url(https://ddragon.leagueoflegends.com/cdn/img/champion/splash/${champMeta.key}_0.jpg)`,
          backgroundSize: "cover",
          backgroundPosition: "center 20%",
          opacity: 0.2,
          zIndex: 0,
          pointerEvents: "none"
        }} />
      )}

      {/* 1. 상단 바 헤더 */}
      <header style={{
        backgroundColor: "rgba(15, 20, 24, 0.7)",
        borderBottom: "1px solid var(--color-slate-panel)",
        position: "relative",
        zIndex: 10,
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
          <Link href="/" style={{ fontSize: "1.5rem", fontWeight: 900, color: "var(--color-bone)" }}>
            OTP<span style={{ color: "var(--color-brass)" }}>.build</span>
          </Link>
          
          <button
            onClick={toggleBookmark}
            style={{
              border: "1px solid var(--color-muted-steel)",
              padding: "0.5rem 1rem",
              borderRadius: "6px",
              fontSize: "0.85rem",
              fontWeight: 700,
              display: "flex",
              alignItems: "center",
              gap: "0.5rem",
              color: isBookmarked ? "var(--color-brass)" : "var(--color-bone)",
              borderColor: isBookmarked ? "var(--color-brass)" : "var(--color-muted-steel)"
            }}
          >
            {isBookmarked ? "★ 장인 팔로우 중" : "☆ 장인 팔로우하기"}
          </button>
        </div>
      </header>

      {/* 2. 상세 정보 컨테이너 (1200px 가로폭 대칭 쏠림 교정) */}
      <main style={{ maxWidth: "1200px", margin: "0 auto", padding: "2.5rem 2rem", position: "relative", zIndex: 10 }}>
        
        {/* 타이틀 헤더 */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "2.5rem", borderBottom: "1px solid rgba(255,255,255,0.06)", paddingBottom: "1.5rem" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "0.5rem" }}>
              <h1 style={{ fontSize: "2.5rem", fontWeight: 900, letterSpacing: "-1%" }}>
                {champMeta.name} <span style={{ color: "var(--color-brass)", fontSize: "1.8rem" }}>인게임 빌드 분석서</span>
              </h1>
            </div>
            <p style={{ color: "var(--color-muted-steel)", fontSize: "1rem" }}>
              {summonerId ? (
                <>대표 장인 최근 플레이 전적 기반 맞춤형 빌드 통계 (lol.ps 스타일)</>
              ) : (
                <>해당 챔피언의 전체 매치 기반 평균 통계</>
              )}
            </p>
          </div>
        </div>

        {/* 고정 그리드 배치 740px + 420px + gap 40px = 1200px 정합 대칭 */}
        <div style={{ display: "grid", gridTemplateColumns: "740px 420px", gap: "2.5rem", width: "100%" }}>
            
          {/* 좌측: 룬, 아이템, 스킬 */}
          <div style={{ display: "flex", flexDirection: "column", gap: "2rem" }}>
              
            {/* 1. 룬 세팅 보드 */}
            <section style={{ backgroundColor: "var(--color-slate-panel)", borderRadius: "8px", padding: "2rem", border: "1px solid rgba(255,255,255,0.03)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" }}>
                <h2 style={{ fontSize: "1.2rem", fontWeight: 900 }}>추천 룬 셋팅 (Most Runes)</h2>
                <button
                  onClick={handleCopyRunes}
                  style={{
                    backgroundColor: "var(--color-brass)",
                    color: "var(--color-ink)",
                    padding: "0.5rem 1rem",
                    borderRadius: "4px",
                    fontSize: "0.8rem",
                    fontWeight: 700,
                    transition: "all 0.15s"
                  }}
                >
                  {copyButtonText}
                </button>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "2rem" }}>
                {/* 주 룬 */}
                <div style={{ borderRight: "1px solid rgba(255,255,255,0.05)", paddingRight: "2rem" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.25rem" }}>
                    {details.runes?.primary_style && runeMap[details.runes.primary_style] && (
                      <img
                        src={`https://ddragon.leagueoflegends.com/cdn/img/${runeMap[details.runes.primary_style].icon}`}
                        alt={runeMap[details.runes.primary_style].name}
                        style={{ width: "24px", height: "24px" }}
                      />
                    )}
                    <div style={{ color: "var(--color-brass)", fontWeight: 800, fontSize: "0.95rem" }}>
                      주 룬 (Primary) - {runeMap[details.runes?.primary_style]?.name || "룬"}
                    </div>
                  </div>
                  
                  <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
                    {details.runes?.selections?.slice(0, 4).map((runeId: number, idx: number) => {
                      const rMeta = runeMap[runeId];
                      return (
                        <div key={idx} style={{
                          backgroundColor: "rgba(255, 255, 255, 0.02)",
                          border: "1px solid rgba(255, 255, 255, 0.06)",
                          borderRadius: "8px",
                          padding: "0.75rem",
                          textAlign: "center",
                          minWidth: "85px",
                          display: "flex",
                          flexDirection: "column",
                          alignItems: "center",
                          gap: "0.4rem"
                        }}>
                          {rMeta ? (
                            <img
                              src={`https://ddragon.leagueoflegends.com/cdn/img/${rMeta.icon}`}
                              alt={rMeta.name}
                              title={rMeta.name}
                              style={{ width: "32px", height: "32px" }}
                            />
                          ) : (
                            <div style={{ width: "32px", height: "32px", backgroundColor: "rgba(0,0,0,0.2)", borderRadius: "50%" }} />
                          )}
                          <div style={{ fontSize: "0.75rem", color: "var(--color-bone)", fontWeight: 700, maxWidth: "80px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {rMeta?.name || `룬 #${runeId}`}
                          </div>
                          <div style={{ fontSize: "0.55rem", color: "var(--color-muted-steel)" }}>
                            {idx === 0 ? "핵심 룬" : `보조 #${idx}`}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* 보조 룬 */}
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.25rem" }}>
                    {details.runes?.sub_style && runeMap[details.runes.sub_style] && (
                      <img
                        src={`https://ddragon.leagueoflegends.com/cdn/img/${runeMap[details.runes.sub_style].icon}`}
                        alt={runeMap[details.runes.sub_style].name}
                        style={{ width: "24px", height: "24px" }}
                      />
                    )}
                    <div style={{ color: "var(--color-muted-steel)", fontWeight: 800, fontSize: "0.95rem" }}>
                      보조 룬 (Sub) - {runeMap[details.runes?.sub_style]?.name || "룬"}
                    </div>
                  </div>
                  
                  <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
                    {details.runes?.selections?.slice(4, 6).map((runeId: number, idx: number) => {
                      const rMeta = runeMap[runeId];
                      return (
                        <div key={idx} style={{
                          backgroundColor: "rgba(255, 255, 255, 0.02)",
                          border: "1px solid rgba(255, 255, 255, 0.06)",
                          borderRadius: "8px",
                          padding: "0.75rem",
                          textAlign: "center",
                          minWidth: "85px",
                          display: "flex",
                          flexDirection: "column",
                          alignItems: "center",
                          gap: "0.4rem"
                        }}>
                          {rMeta ? (
                            <img
                              src={`https://ddragon.leagueoflegends.com/cdn/img/${rMeta.icon}`}
                              alt={rMeta.name}
                              title={rMeta.name}
                              style={{ width: "32px", height: "32px" }}
                            />
                          ) : (
                            <div style={{ width: "32px", height: "32px", backgroundColor: "rgba(0,0,0,0.2)", borderRadius: "50%" }} />
                          )}
                          <div style={{ fontSize: "0.75rem", color: "var(--color-bone)", fontWeight: 700, maxWidth: "80px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {rMeta?.name || `룬 #${runeId}`}
                          </div>
                          <div style={{ fontSize: "0.55rem", color: "var(--color-muted-steel)" }}>
                            보조 룬
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </section>

            {/* 2. 아이템 빌드 타임라인 */}
            <section style={{ backgroundColor: "var(--color-slate-panel)", borderRadius: "8px", padding: "2rem", border: "1px solid rgba(255,255,255,0.03)" }}>
              <h2 style={{ fontSize: "1.2rem", fontWeight: 900, marginBottom: "1.5rem" }}>아이템 빌드 히스토리 (Timeline)</h2>
              
              {details.items_timeline?.length === 0 ? (
                <p style={{ color: "var(--color-muted-steel)", fontSize: "0.9rem" }}>수집된 아이템 구매 히스토리가 없습니다.</p>
              ) : (
                <div style={{
                  display: "flex",
                  gap: "1.2rem",
                  overflowX: "auto",
                  paddingBottom: "1rem"
                }}>
                  {details.items_timeline.map((item: any, idx: number) => (
                    <div key={idx} style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "1.2rem",
                      flexShrink: 0
                    }}>
                      <div style={{
                        backgroundColor: "var(--color-ink)",
                        border: "1px solid rgba(255,255,255,0.05)",
                        borderRadius: "8px",
                        padding: "0.75rem 1rem",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        gap: "0.5rem",
                        minWidth: "90px"
                      }}>
                        <img
                          src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/item/${item.item_id}.png`}
                          alt={`아이템 ${item.item_id}`}
                          onError={(e) => {
                            e.currentTarget.style.display = "none";
                          }}
                          style={{ width: "40px", height: "40px", borderRadius: "6px" }}
                        />
                        <div style={{ fontSize: "0.75rem", fontFamily: "var(--font-data)", color: "var(--color-brass)", fontWeight: 700 }}>
                          {item.avg_buy_time_min}분
                        </div>
                        <div style={{ fontSize: "0.6rem", color: "var(--color-muted-steel)" }}>
                          구매 횟수: {item.buy_count}회
                        </div>
                      </div>

                      {idx < details.items_timeline.length - 1 && (
                        <div style={{ color: "var(--color-muted-steel)", fontSize: "1.2rem", fontWeight: 700 }}>
                          ➔
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 3. 스킬 트리 */}
            <section style={{ backgroundColor: "var(--color-slate-panel)", borderRadius: "8px", padding: "2rem", border: "1px solid rgba(255,255,255,0.03)" }}>
              <h2 style={{ fontSize: "1.2rem", fontWeight: 900, marginBottom: "1.5rem" }}>스킬 마스터 테크트리 (Skills)</h2>
              <div style={{
                backgroundColor: "var(--color-ink)",
                padding: "1.25rem",
                borderRadius: "8px",
                border: "1px solid rgba(255,255,255,0.04)",
                color: "var(--color-bone)"
              }}>
                {renderSkillPath(details.skills_tree?.order)}
              </div>
            </section>

          </div>

          {/* 우측 Panel (420px): 스펠 및 소환사 정보 */}
          <div style={{ display: "flex", flexDirection: "column", gap: "2rem" }}>
              
            {/* 1. 소환사 스펠 */}
            <section style={{ backgroundColor: "var(--color-slate-panel)", borderRadius: "8px", padding: "2rem", border: "1px solid rgba(255,255,255,0.03)" }}>
              <h2 style={{ fontSize: "1.1rem", fontWeight: 900, marginBottom: "1.25rem" }}>소환사 스펠 (Spells)</h2>
              <div style={{ display: "flex", gap: "1rem" }}>
                {details.spells?.spell1_id && (
                  <div style={{ display: "flex", alignItems: "center" }}>
                    <img
                      src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/spell/${getSpellKey(details.spells.spell1_id)}.png`}
                      alt="스펠1"
                      style={{ width: "48px", height: "48px", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.1)" }}
                    />
                  </div>
                )}
                {details.spells?.spell2_id && (
                  <div style={{ display: "flex", alignItems: "center" }}>
                    <img
                      src={`https://ddragon.leagueoflegends.com/cdn/14.12.1/img/spell/${getSpellKey(details.spells.spell2_id)}.png`}
                      alt="스펠2"
                      style={{ width: "48px", height: "48px", borderRadius: "8px", border: "1px solid rgba(255,255,255,0.1)" }}
                    />
                  </div>
                )}
              </div>
            </section>

            {/* 2. 장인 플레이어 카드 정보 */}
            {summonerId && (
              <section style={{ backgroundColor: "var(--color-slate-panel)", borderRadius: "8px", padding: "2rem", border: "1px solid rgba(255,255,255,0.03)", display: "flex", flexDirection: "column", gap: "1rem" }}>
                <h2 style={{ fontSize: "1.1rem", fontWeight: 900 }}>장인 분석 요약</h2>
                <hr style={{ border: 0, borderBottom: "1px solid rgba(255, 255, 255, 0.05)" }} />
                
                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", fontSize: "0.9rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--color-muted-steel)" }}>플레이 라인:</span>
                    <span style={{ fontWeight: 700, color: "var(--color-brass)" }}>
                      {details.lane === "UTILITY" ? "SUPPORT" : details.lane}
                    </span>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--color-muted-steel)" }}>최근 분석 매치수:</span>
                    <span style={{ fontWeight: 700 }}>{details.total_matches}경기</span>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--color-muted-steel)" }}>조커 빌드 여부:</span>
                    <span>
                      {details.is_joker_build ? (
                        <span style={{ color: "var(--color-cyan)", fontWeight: 900 }}>검출됨 (조커)</span>
                      ) : (
                        <span style={{ color: "var(--color-muted-steel)" }}>일반 빌드</span>
                      )}
                    </span>
                  </div>
                </div>
              </section>
            )}

          </div>

        </div>
      </main>
    </div>
  );
}
