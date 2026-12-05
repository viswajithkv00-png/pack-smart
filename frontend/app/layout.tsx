import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PackSmart | Make every space count",
  description: "A thoughtful workspace for planning smarter package arrangements.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
