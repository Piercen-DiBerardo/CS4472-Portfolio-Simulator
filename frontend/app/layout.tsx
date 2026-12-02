import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {title: "Portfolio Lab | Explore the possibilities", description: "Build a hypothetical portfolio and explore its historical performance, risk, and diversification."};
export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
