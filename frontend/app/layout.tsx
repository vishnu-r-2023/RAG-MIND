import type { Metadata } from "next";
import { Inter, Dancing_Script, Satisfy, Great_Vibes } from "next/font/google";
import { Toaster } from "sonner";

import { Providers } from "@/app/providers";
import "@/styles/globals.css";

const inter = Inter({ subsets: ["latin"], display: "swap" });
const dancingScript = Dancing_Script({ subsets: ["latin"], variable: "--font-cursive-dancing", display: "swap" });
const satisfy = Satisfy({ weight: "400", subsets: ["latin"], variable: "--font-cursive-satisfy", display: "swap" });
const greatVibes = Great_Vibes({ weight: "400", subsets: ["latin"], variable: "--font-cursive-vibes", display: "swap" });

export const metadata: Metadata = {
  title: "RAG MIND",
  description: "AI document search and RAG chatbot"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.className} ${dancingScript.variable} ${satisfy.variable} ${greatVibes.variable}`}>
        <Providers>
          {children}
          <Toaster richColors closeButton position="top-right" />
        </Providers>
      </body>
    </html>
  );
}
