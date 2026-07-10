"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchCampaigns, searchCampaigns, type CampaignQuery } from "@/lib/api";
import type { Campaign } from "@/lib/types";
import { TYPE_LABELS } from "@/lib/types";
import CampaignTable from "@/components/CampaignTable";

const SORTS = [
  { value: "quality_score", label: "Quality" },
  { value: "roi_percent", label: "ROI %" },
  { value: "end_date", label: "Ending soonest" },
  { value: "first_seen_at", label: "Newest" },
  { value: "reward_value_usd", label: "Reward" },
];

export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<CampaignQuery>({
    sort_by: "quality_score",
    sort_dir: "desc",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      if (q.trim().length >= 2) {
        const results = await searchCampaigns(q.trim());
        setCampaigns(results);
        setTotal(results.length);
      } else {
        const data = await fetchCampaigns({ ...filters, page, page_size: 25 });
        setCampaigns(data.items);
        setTotal(data.total);
      }
    } catch {
      setCampaigns([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [filters, page, q]);

  useEffect(() => {
    const timer = setTimeout(load, q ? 300 : 0);
    return () => clearTimeout(timer);
  }, [load, q]);

  const set = (patch: Partial<CampaignQuery>) => {
    setPage(1);
    setFilters((f) => ({ ...f, ...patch }));
  };

  const select = "card px-2 py-1.5 text-sm bg-surface";

  return (
    <div className="space-y-4">
      {/* one filter row above the content it scopes */}
      <div className="flex flex-wrap items-center gap-2">
        <input
          className={`${select} w-56`}
          placeholder="Search campaigns…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select
          className={select}
          value={filters.campaign_type ?? ""}
          onChange={(e) => set({ campaign_type: e.target.value || undefined })}
        >
          <option value="">All types</option>
          {Object.entries(TYPE_LABELS).map(([slug, label]) => (
            <option key={slug} value={slug}>
              {label}
            </option>
          ))}
        </select>
        <select
          className={select}
          value={filters.roi_rating ?? ""}
          onChange={(e) => set({ roi_rating: e.target.value || undefined })}
        >
          <option value="">Any ROI rating</option>
          <option value="excellent">Excellent</option>
          <option value="good">Good</option>
          <option value="average">Average</option>
          <option value="poor">Poor</option>
        </select>
        <select
          className={select}
          value={filters.kyc_required === undefined ? "" : String(filters.kyc_required)}
          onChange={(e) =>
            set({ kyc_required: e.target.value === "" ? undefined : e.target.value === "true" })
          }
        >
          <option value="">KYC: any</option>
          <option value="false">No KYC</option>
          <option value="true">KYC required</option>
        </select>
        <select
          className={select}
          value={filters.deposit_max_usd ?? ""}
          onChange={(e) =>
            set({ deposit_max_usd: e.target.value ? Number(e.target.value) : undefined })
          }
        >
          <option value="">Any deposit</option>
          <option value="0">No deposit</option>
          <option value="50">≤ $50</option>
          <option value="100">≤ $100</option>
          <option value="500">≤ $500</option>
        </select>
        <select
          className={select}
          value={filters.sort_by}
          onChange={(e) =>
            set({ sort_by: e.target.value, sort_dir: e.target.value === "end_date" ? "asc" : "desc" })
          }
        >
          {SORTS.map((s) => (
            <option key={s.value} value={s.value}>
              Sort: {s.label}
            </option>
          ))}
        </select>
      </div>

      <section className={`card p-4 ${loading ? "opacity-60" : ""}`}>
        <div className="mb-2 text-xs text-muted">{total.toLocaleString()} campaigns</div>
        <CampaignTable campaigns={campaigns} />
        {!q && total > 25 ? (
          <div className="mt-3 flex items-center justify-end gap-2 text-sm">
            <button
              className="card px-3 py-1 disabled:opacity-40"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Prev
            </button>
            <span className="text-muted">
              {page} / {Math.max(1, Math.ceil(total / 25))}
            </span>
            <button
              className="card px-3 py-1 disabled:opacity-40"
              disabled={page >= Math.ceil(total / 25)}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        ) : null}
      </section>
    </div>
  );
}
