import type { Metadata } from "next";
import { JetBrains_Mono } from "next/font/google";
import "./globals.css";

// 수치 데이터에 사용할 고정폭(Monospace) JetBrains Mono 폰트 로드
const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-data",
  display: "swap",
  weight: ["400", "700"],
});

// SEO 최적화 메타데이터 구성 (WCAG 및 SEO 권장 준수)
export const metadata: Metadata = {
  title: "OTP.build - LoL 천상계 장인 맞춤형 빌드 큐레이션",
  description: "오직 다이아몬드 2 이상 천상계 소환사들의 실전 가치가 입증된 챔피언 장인 빌드 및 뉴메타 조커 빌드 정보를 분석하여 제공합니다.",
  keywords: ["롤 장인", "OTP", "롤 빌드", "뉴메타", "조커빌드", "롤 통계"],
  openGraph: {
    title: "OTP.build - LoL 천상계 장인 맞춤형 빌드 큐레이션",
    description: "다이아 2 이상 천상계 장인의 실시간 최적 빌드 정보를 한눈에 확인하세요.",
    type: "website",
  }
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko" className={jetbrainsMono.variable}>
      <body>
        {children}
      </body>
    </html>
  );
}
