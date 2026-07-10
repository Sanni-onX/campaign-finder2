"use client";

import { useEffect, useState } from "react";
import { fetchCampaigns, fetchStats } from "@/lib/api";
import type { Campaign, Stats } from "@/lib/types";
import StatTile, { compact } from "@/components/StatTile";
import CampaignTable from "@/components/CampaignTable";
import { CampaignsByTypeChart, RatingChart } from "@/components/charts";

export default function OverviewPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [top, setTop] = useState<Campaign[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      fetchStats(),
      fetchCampaigns({ page_size: 10, sort_by: "quality_score", sort_dir: "desc" }),
    ])
      .then(([s, c]) => {
        setStats(s);
        setTop(c.items);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) {
    return (
      <p className="py-10 text-center text-sm text-muted">
        Could not reach the API ({error}). Is the backend running?
      </p>
    );
  }
  if (!stats) return <p className="py-10 text-center text-sm text-muted">Loading…</p>;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <StatTile label="Active campaigns" value={compact(stats.active_campaigns)} />
        <StatTile label="New this week" value={compact(stats.new_last_7_days)} />
        <StatTile label="Ending within 7 days" value={compact(stats.ending_soon_7_days)} />
        <StatTile
          label="Avg quality score"
          value={stats.avg_quality_score != null ? stats.avg_quality_score.toFixed(0) : "—"}
          hint="out of 100"
        />
        <StatTile
          label="LLM spend, 30 days"
          value={`$${stats.llm_cost_last_30_days.toFixed(2)}`}
          hint={`${compact(stats.pages_crawled_last_24h)} pages crawled / 24h`}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card p-4">
          <h2 className="mb-3 text-sm font-medium text-ink-2">Active campaigns by type</h2>
          <CampaignsByTypeChart data={stats.campaigns_by_type} />
        </section>
        <section className="card p-4">
          <h2 className="mb-3 text-sm font-medium text-ink-2">ROI rating distribution</h2>
          <RatingChart data={stats.campaigns_by_rating} />
        </section>
      </div>

      <section className="card p-4">
        <h2 className="mb-3 text-sm font-medium text-ink-2">Top campaigns by quality</h2>
        <CampaignTable campaigns={top} />
      </section>
    </div>
  );
}
