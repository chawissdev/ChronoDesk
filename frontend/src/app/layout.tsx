import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { Suspense } from "react";
import Nav from "@/components/Nav";
import NavLang, { NavLangFallback } from "@/components/NavLang";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ChronoDesk",
  description:
    "Crypto research platform: news, BTC options, time-aware GraphRAG chat and a daily market brief in one place.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <Nav>
          <Suspense fallback={<NavLangFallback />}>
            <NavLang />
          </Suspense>
        </Nav>
        <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-10">
          {children}
        </main>
        <footer className="border-t border-white/10 py-6 text-center text-xs text-zinc-500">
          ChronoDesk · research tool, not investment advice
        </footer>
      </body>
    </html>
  );
}
