export interface Campaign {
  id: string;
  platform_id: string;
  name: string;
  campaign_type: string;
  summary: string | null;
  url: string;
  action_required: string | null;
  reward_text: string | null;
  reward_value_usd: number | null;
  reward_currency: string | null;
  reward_type: string | null;
  deposit_required: boolean | null;
  deposit_min_usd: number | null;
  minimum_trade_usd: number | null;
  minimum_volume_usd: number | null;
  kyc_required: boolean | null;
  geo_restrictions: string[];
  start_date: string | null;
  end_date: string | null;
  estimated_time_hours: number | null;
  difficulty: string | null;
  lockup_days: number | null;
  withdrawal_restrictions: string | null;
  roi_percent: number | null;
  roi_rating: "excellent" | "good" | "average" | "poor" | null;
  estimated_profit_usd: number | null;
  risk_score: number | null;
  quality_score: number | null;
  confidence: number;
  extraction_method: string;
  status: string;
  first_seen_at: string;
  last_seen_at: string;
}

export interface Platform {
  id: string;
  domain: string;
  name: string;
  website_url: string;
  industry: string;
  country: string | null;
  socials: Record<string, string>;
  priority: number;
  trust_score: number;
  risk_score: number;
  popularity: number;
  campaign_count: number;
  avg_reward_usd: number | null;
  campaign_frequency_per_month: number | null;
  last_crawled_at: string | null;
}

export interface CampaignDetail extends Campaign {
  platform: Platform;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Stats {
  total_campaigns: number;
  active_campaigns: number;
  total_platforms: number;
  campaigns_by_type: Record<string, number>;
  campaigns_by_rating: Record<string, number>;
  new_last_7_days: number;
  ending_soon_7_days: number;
  avg_quality_score: number | null;
  llm_cost_last_30_days: number;
  pages_crawled_last_24h: number;
}

export const TYPE_LABELS: Record<string, string> = {
  deposit_bonus: "Deposit Bonus",
  cashback: "Cashback",
  referral: "Referral",
  quest: "Quest",
  trading_competition: "Trading Competition",
  trading_rewards: "Trading Rewards",
  staking_rewards: "Staking Rewards",
  welcome_bonus: "Welcome Bonus",
  signup_bonus: "Sign-up Bonus",
  prediction_rewards: "Prediction Rewards",
  airdrop: "Airdrop",
  loyalty_program: "Loyalty Program",
  seasonal_promotion: "Seasonal Promotion",
  points_campaign: "Points Campaign",
  nft_campaign: "NFT Campaign",
  social_campaign: "Social Campaign",
  other: "Other",
};
