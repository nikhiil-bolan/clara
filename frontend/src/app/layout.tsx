import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CLARA — AI Detection, Humanizer & Writing Tools",
  description: "Understand your writing, humanize AI-assisted text and rewrite in natural language. One thoughtful workspace for better writing.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
