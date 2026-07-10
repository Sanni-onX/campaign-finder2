"use client";

import Link from "next/link";
import type { Campaign } from "@/lib/types";
import { TYPE_LABELS } from "@/lib/types";

const RATING_DOT: Record<string, string> = {
  poor: "var(--ord-1)",
  average: "var(--ord-2)",
  good: "var(--ord-3)",
  excellent: "var(--ord-4)",
};

export default function CampaignTable({ campaigns }: { campaigns: Campaign[] }) {
  if (campaigns.length === 0) {
    return <p className="py-8 text-center text-sm text-muted">No campaigns match the filters.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-hairline text-left text-xs text-muted">
            <th className="py-2 pr-3 font-medium">Campaign</th>
            <th className="py-2 pr-3 font-medium">Type</th>
            <th className="py-2 pr-3 font-medium">Reward</th>
            <th className="py-2 pr-3 font-medium text-right">Min deposit</th>
            <th className="py-2 pr-3 font-medium text-right">Quality</th>
            <th className="py-2 pr-3 font-medium">ROI</th>
            <th className="py-2 font-medium">Ends</th>
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {campaigns.map((c) => (
            <tr key={c.id} className="border-b border-hairline last:border-0">
              <td className="max-w-64 truncate py-2.5 pr-3">
                <Link href={`/campaigns/${c.id}`} className="font-medium hover:underline">
                  {c.name}
                </Link>
              </td>
              <td className="py-2.5 pr-3 text-ink-2">{TYPE_LABELS[c.campaign_type] ?? c.campaign_type}</td>
              <td className="max-w-40 truncate py-2.5 pr-3">{c.reward_text ?? "—"}</td>
              <td className="py-2.5 pr-3 text-right">
                {c.deposit_min_usd != null ? `$${c.deposit_min_usd.toLocaleString()}` : "—"}
              </td>
              <td className="py-2.5 pr-3 text-right">
                {c.quality_score != null ? c.quality_score.toFixed(0) : "—"}
              </td>
              <td className="py-2.5 pr-3">
                {c.roi_rating ? (
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      aria-hidden
                      className="inline-block h-2 w-2 rounded-full"
                      style={{ background: RATING_DOT[c.roi_rating] }}
                    />
                    <span className="capitalize text-ink-2">{c.roi_rating}</span>
                  </span>
                ) : (
                  "—"
                )}
              </td>
              <td className="py-2.5 text-ink-2">{c.end_date ?? "open"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
