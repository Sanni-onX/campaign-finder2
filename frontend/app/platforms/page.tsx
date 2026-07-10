"use client";

import { useEffect, useState } from "react";
import { fetchPlatforms } from "@/lib/api";
import type { Platform } from "@/lib/types";

export default function PlatformsPage() {
  const [platforms, setPlatforms] = useState<Platform[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    fetchPlatforms()
      .then(setPlatforms)
      .finally(() => setLoaded(true));
  }, []);

  if (!loaded) return <p className="py-10 text-center text-sm text-muted">Loading…</p>;

  return (
    <section className="card p-4">
      <h1 className="mb-3 text-sm font-medium text-ink-2">
        Tracked platforms ({platforms.length})
      </h1>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-hairline text-left text-xs text-muted">
              <th className="py-2 pr-3 font-medium">Platform</th>
              <th className="py-2 pr-3 font-medium">Industry</th>
              <th className="py-2 pr-3 font-medium text-right">Campaigns</th>
              <th className="py-2 pr-3 font-medium text-right">Avg reward</th>
              <th className="py-2 pr-3 font-medium text-right">Trust</th>
              <th className="py-2 font-medium">Last crawled</th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {platforms.map((p) => (
              <tr key={p.id} className="border-b border-hairline last:border-0">
                <td className="py-2.5 pr-3">
                  <a href={p.website_url} target="_blank" rel="noopener noreferrer"
                     className="font-medium hover:underline">
                    {p.name}
                  </a>
                  <span className="ml-2 text-xs text-muted">{p.domain}</span>
                </td>
                <td className="py-2.5 pr-3 capitalize text-ink-2">
                  {p.industry.replaceAll("_", " ")}
                </td>
                <td className="py-2.5 pr-3 text-right">{p.campaign_count}</td>
                <td className="py-2.5 pr-3 text-right">
                  {p.avg_reward_usd != null ? `$${p.avg_reward_usd.toLocaleString()}` : "—"}
                </td>
                <td className="py-2.5 pr-3 text-right">{(p.trust_score * 100).toFixed(0)}%</td>
                <td className="py-2.5 text-ink-2">
                  {p.last_crawled_at ? new Date(p.last_crawled_at).toLocaleString() : "queued"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
