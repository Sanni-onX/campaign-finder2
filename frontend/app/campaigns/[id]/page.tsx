"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { fetchCampaign, fetchCampaignHistory } from "@/lib/api";
import type { CampaignDetail } from "@/lib/types";
import { TYPE_LABELS } from "@/lib/types";

interface HistoryRow {
  change_type: string;
  old_value: unknown;
  new_value: unknown;
  created_at: string;
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm">{value ?? "—"}</dd>
    </div>
  );
}

export default function CampaignDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [campaign, setCampaign] = useState<CampaignDetail | null>(null);
  const [history, setHistory] = useState<HistoryRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    fetchCampaign(id).then(setCampaign).catch((e: Error) => setError(e.message));
    fetchCampaignHistory(id).then(setHistory).catch(() => undefined);
  }, [id]);

  if (error) return <p className="py-10 text-center text-sm text-muted">Not found ({error}).</p>;
  if (!campaign) return <p className="py-10 text-center text-sm text-muted">Loading…</p>;

  const money = (v: number | null) => (v != null ? `$${v.toLocaleString()}` : null);

  return (
    <div className="space-y-4">
      <div>
        <div className="text-xs uppercase tracking-wide text-muted">
          {TYPE_LABELS[campaign.campaign_type] ?? campaign.campaign_type} ·{" "}
          {campaign.platform.name}
        </div>
        <h1 className="mt-1 text-2xl font-semibold">{campaign.name}</h1>
        {campaign.summary ? <p className="mt-2 max-w-2xl text-sm text-ink-2">{campaign.summary}</p> : null}
        <a
          href={campaign.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-block text-sm text-accent hover:underline"
        >
          Visit campaign page ↗
        </a>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <section className="card p-4 lg:col-span-2">
          <h2 className="mb-3 text-sm font-medium text-ink-2">Details</h2>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-3">
            <Field label="Reward" value={campaign.reward_text} />
            <Field label="Reward (USD)" value={money(campaign.reward_value_usd)} />
            <Field label="Action required" value={campaign.action_required} />
            <Field label="Min deposit" value={money(campaign.deposit_min_usd)} />
            <Field label="Min trade" value={money(campaign.minimum_trade_usd)} />
            <Field label="Min volume" value={money(campaign.minimum_volume_usd)} />
            <Field
              label="KYC"
              value={campaign.kyc_required == null ? null : campaign.kyc_required ? "Required" : "Not required"}
            />
            <Field
              label="Geo restrictions"
              value={campaign.geo_restrictions.length ? campaign.geo_restrictions.join(", ") : "None known"}
            />
            <Field label="Difficulty" value={campaign.difficulty} />
            <Field label="Starts" value={campaign.start_date} />
            <Field label="Ends" value={campaign.end_date ?? "open-ended"} />
            <Field
              label="Est. time"
              value={campaign.estimated_time_hours != null ? `${campaign.estimated_time_hours} h` : null}
            />
            <Field label="Lockup" value={campaign.lockup_days != null ? `${campaign.lockup_days} days` : null} />
            <Field label="Withdrawal restrictions" value={campaign.withdrawal_restrictions} />
            <Field
              label="Extraction"
              value={`${campaign.extraction_method}${campaign.confidence ? ` · ${(campaign.confidence * 100).toFixed(0)}% confidence` : ""}`}
            />
          </dl>
        </section>

        <section className="card p-4">
          <h2 className="mb-3 text-sm font-medium text-ink-2">Scores</h2>
          <dl className="space-y-4">
            <Field
              label="Quality score"
              value={campaign.quality_score != null ? `${campaign.quality_score.toFixed(0)} / 100` : null}
            />
            <Field
              label="ROI"
              value={
                campaign.roi_percent != null
                  ? `${campaign.roi_percent.toFixed(1)}% (${campaign.roi_rating ?? "unrated"})`
                  : null
              }
            />
            <Field label="Est. profit" value={money(campaign.estimated_profit_usd)} />
            <Field
              label="Risk score"
              value={campaign.risk_score != null ? campaign.risk_score.toFixed(2) : null}
            />
            <Field
              label="Platform trust"
              value={`${(campaign.platform.trust_score * 100).toFixed(0)}%`}
            />
          </dl>
        </section>
      </div>

      {history.length > 0 ? (
        <section className="card p-4">
          <h2 className="mb-3 text-sm font-medium text-ink-2">Change history</h2>
          <ul className="space-y-2 text-sm">
            {history.map((h, i) => (
              <li key={i} className="flex gap-3">
                <span className="w-40 shrink-0 text-muted">
                  {new Date(h.created_at).toLocaleString()}
                </span>
                <span className="capitalize">{h.change_type.replaceAll("_", " ")}</span>
                {h.new_value ? (
                  <span className="truncate text-ink-2">{JSON.stringify(h.new_value)}</span>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
