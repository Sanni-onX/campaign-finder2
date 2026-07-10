import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Campaign Intelligence",
  description: "Autonomous discovery of promotional campaigns",
};

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/campaigns", label: "Campaigns" },
  { href: "/platforms", label: "Platforms" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="mx-auto max-w-6xl px-4 pb-16">
          <header className="flex items-baseline justify-between border-b border-hairline py-5">
            <div className="flex items-baseline gap-8">
              <span className="text-lg font-semibold tracking-tight">
                Campaign Intelligence
              </span>
              <nav className="flex gap-5 text-sm text-ink-2">
                {NAV.map((item) => (
                  <Link key={item.href} href={item.href} className="hover:text-ink">
                    {item.label}
                  </Link>
                ))}
              </nav>
            </div>
            <a
              href={`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/feed.rss`}
              className="text-xs text-muted hover:text-ink-2"
            >
              RSS feed
            </a>
          </header>
          <main className="pt-6">{children}</main>
        </div>
      </body>
    </html>
  );
}
