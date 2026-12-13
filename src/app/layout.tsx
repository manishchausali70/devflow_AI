import type { Metadata } from "next";
import LiquidCursor from "../components/marketing/liquid-cursor";
import "./globals.css";

export const metadata: Metadata = {
  title: "DevFlow AI",
  description: "A visual multi-agent AI workspace",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        {children}
        <LiquidCursor />
      </body>
    </html>
  );
}
