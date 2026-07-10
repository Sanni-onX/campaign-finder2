import type { Campaign, CampaignDetail, Paginated, Platform, Stats } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function get<T>(path: string): Promise<T> {
  const resp = await fetch(`${API}${path}`, { cache: "no-store" });
  if (!resp.ok) throw new Error(`${resp.status} ${resp.statusText} on ${path}`);
  return resp.json() as Promise<T>;
}

export const fetchStats = () => get<Stats>("/stats");

export interface CampaignQuery {
  page?: number;
  page_size?: number;
  campaign_type?: string;
  kyc_required?: boolean;
  deposit_max_usd?: number;
  min_quality?: number;
  roi_rating?: string;
  ending_within_days?: number;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
  status?: string;
}

export function fetchCampaigns(query: CampaignQuery = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  return get<Paginated<Campaign>>(`/campaigns?${params.toString()}`);
}

export const fetchCampaign = (id: string) => get<CampaignDetail>(`/campaigns/${id}`);
export const fetchCampaignHistory = (id: string) =>
  get<Array<{ change_type: string; old_value: unknown; new_value: unknown; created_at: string }>>(
    `/campaigns/${id}/history`,
  );
export const fetchPlatforms = () => get<Platform[]>("/platforms?has_campaigns=false&limit=200");
export const searchCampaigns = (q: string) =>
  get<Campaign[]>(`/search?q=${encodeURIComponent(q)}`);
