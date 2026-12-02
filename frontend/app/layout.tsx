import type { Metadata } from "next";
// Self-hosted typefaces for the public site (no third-party font requests, so the CSP stays strict).
import "@fontsource-variable/newsreader/opsz.css";
import "@fontsource-variable/newsreader/opsz-italic.css";
import "@fontsource-variable/hanken-grotesk/index.css";
import "./globals.css";
import "./theme.css";

export const metadata: Metadata = { title: "ConferenceBookManager", description: "Secure conference book management" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
