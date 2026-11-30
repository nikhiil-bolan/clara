import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CLARA — Words, reimagined",
  description: "CLARA AI writing and content intelligence platform.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
