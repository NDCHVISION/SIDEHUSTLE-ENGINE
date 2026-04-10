import type { Metadata } from "next";
import { Bebas_Neue, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const bebas = Bebas_Neue({
  weight: "400",
  variable: "--font-bebas",
  subsets: ["latin"],
  display: "swap",
});

const jetbrains = JetBrains_Mono({
  variable: "--font-jetbrains",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "NDCH-SH — Sidehustle Engine",
  description:
    "Distributed media orchestration system for automated YouTube, TikTok, and Instagram publishing.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${bebas.variable} ${jetbrains.variable} h-full`}>
      <body className="min-h-full flex flex-col bg-brand-offBlack text-brand-white antialiased">
        {children}
      </body>
    </html>
  );
}
