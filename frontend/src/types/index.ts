import type { CategoryValue, ConditionValue } from "@/lib/constants";

export interface ProfilePublic {
  id: string;
  display_name: string;
  bio: string;
  avatar_url: string | null;
  city: string;
  reputation_score: number;
  completed_trades_count: number;
  phone_verified: boolean;
  created_at: string;
}

export interface ProfilePrivate extends ProfilePublic {
  latitude: number | null;
  longitude: number | null;
  contact_preference: "in_app" | "email" | "phone";
  role: "user" | "moderator" | "admin";
  is_suspended: boolean;
  updated_at: string;
}

export interface ListingImage {
  id: string;
  listing_id: string;
  storage_path: string;
  public_url: string;
  sort_order: number;
  is_primary: boolean;
  created_at: string;
}

export interface WantedPreference {
  id?: string;
  listing_id?: string;
  desired_title: string;
  desired_category?: CategoryValue | null;
  desired_description?: string;
  min_condition?: ConditionValue | null;
  approx_value_min?: number | null;
  approx_value_max?: number | null;
  created_at?: string;
}

export interface Listing {
  id: string;
  owner_id: string;
  title: string;
  description: string;
  category: CategoryValue;
  condition: ConditionValue;
  status: "available" | "reserved" | "traded" | "archived" | "removed";
  approx_value: number | null;
  currency: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  search_radius_km: number;
  tags: string[];
  images: ListingImage[];
  wanted_preferences: WantedPreference[];
  owner: ProfilePublic | null;
  is_saved: boolean;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface MatchBreakdownSide {
  score: number;
  similarity: number;
  category: number;
  geo: number;
  value: number;
  condition: number;
}

export interface MatchExplanation {
  summary?: string;
  reasons?: string[];
  distance_km?: number | null;
  forward_want?: string;
  reverse_want?: string;
  breakdown?: {
    forward: MatchBreakdownSide;
    reverse: MatchBreakdownSide;
  };
}

export interface DirectMatch {
  id: string;
  source_listing_id: string;
  target_listing_id: string;
  forward_score: number;
  reverse_score: number;
  mutual_score: number;
  explanation: MatchExplanation;
  computed_at: string;
  source_listing: Listing;
  target_listing: Listing;
}

export interface MatchRecomputeResponse {
  matches_found: number;
  notifications_created: number;
  items: DirectMatch[];
}

export type TradeStatus =
  | "pending"
  | "negotiating"
  | "accepted"
  | "confirmed"
  | "completed"
  | "cancelled"
  | "expired";

export interface TradeItem {
  id: string;
  listing_id: string;
  from_user_id: string;
  to_user_id: string;
  is_active: boolean;
  listing: Listing | null;
}

export interface TradeOffer {
  id: string;
  trade_id: string;
  proposed_by_id: string;
  proposed_by: ProfilePublic | null;
  snapshot: {
    offered?: { id: string; title: string; city?: string }[];
    requested?: { id: string; title: string; city?: string }[];
    meetup_location?: string | null;
    meetup_at?: string | null;
  };
  message: string;
  status: "open" | "accepted" | "rejected" | "superseded";
  created_at: string;
}

export interface Trade {
  id: string;
  trade_type: "direct" | "cycle";
  cycle_id: string | null;
  initiator_id: string;
  responder_id: string | null;
  initiator: ProfilePublic | null;
  responder: ProfilePublic | null;
  status: TradeStatus;
  current_turn_user_id: string | null;
  initiator_confirmed_handoff: boolean;
  responder_confirmed_handoff: boolean;
  meetup_location: string | null;
  meetup_at: string | null;
  expires_at: string | null;
  items: TradeItem[];
  offers: TradeOffer[];
  created_at: string;
  updated_at: string;
}

export interface AppNotification {
  id: string;
  user_id: string;
  type: "match" | "cycle_invite" | "trade_update" | "message" | "moderation";
  title: string;
  body: string;
  link_url: string | null;
  metadata: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: AppNotification[];
  total: number;
  unread_count: number;
  limit: number;
  offset: number;
}
