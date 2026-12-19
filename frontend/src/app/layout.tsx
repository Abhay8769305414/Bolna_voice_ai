import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VoiceTrace RCA — Voice AI Analyst Workbench",
  description:
    "Call trace debugging, SQL hypothesis testing, webhook replay, and structured RCA workbench.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-obsidian-950 font-sans text-slate-200 antialiased">
        {children}
      </body>
    </html>
  );
}
