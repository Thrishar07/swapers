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

export interface AIValuation {
  min_value: number | null;
  max_value: number | null;
  currency: string;
  confidence: "low" | "medium" | "high";
  disclaimer: string;
  reasoning: string;
  provider: string;
}

export interface AIListingDraft {
  title: string;
  category: CategoryValue;
  condition_hint: ConditionValue;
  description: string;
  tags: string[];
  suggested_wants: string[];
  provider: string;
  note: string;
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
  ai_valuation?: AIValuation | null;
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

export interface CycleParticipant {
  id: string;
  user_id: string;
  offered_listing_id: string;
  receives_listing_id: string;
  hop_order: number;
  edge_score: number;
  edge_reason: string;
  decision: "pending" | "accepted" | "rejected";
  handoff_confirmed: boolean;
  responded_at: string | null;
  user: ProfilePublic | null;
  offered_listing: Listing | null;
  receives_listing: Listing | null;
}

export interface BarterCycle {
  id: string;
  canonical_hash: string;
  cycle_length: number;
  overall_score: number;
  min_edge_score: number;
  avg_edge_score: number;
  value_fairness_score: number;
  geo_score: number;
  max_distance_km: number | null;
  status: "suggested" | "pending_approvals" | "confirmed" | "completed" | "cancelled" | "expired";
  explanation: { summary?: string; reasons?: string[] };
  expires_at: string | null;
  participants: CycleParticipant[];
  created_at: string;
  updated_at: string;
}

export interface CycleDiscoverResponse {
  cycles_found: number;
  new_cycles_saved: number;
  expired_updated: number;
  items: BarterCycle[];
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

export interface ChatMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender: ProfilePublic | null;
  body: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  conversation_type: "direct" | "trade" | "cycle";
  trade_id: string | null;
  cycle_id: string | null;
  title: string;
  participants: ProfilePublic[];
  last_message: ChatMessage | null;
  updated_at: string;
}

export interface Review {
  id: string;
  trade_id: string;
  reviewer_id: string;
  reviewee_id: string;
  reviewer: ProfilePublic | null;
  rating: number;
  comment: string;
}

export interface AdminStats {
  total_users: number;
  suspended_users: number;
  active_listings: number;
  reserved_listings: number;
  completed_trades: number;
  pending_trades: number;
  active_cycles: number;
  open_reports: number;
  listings_by_category: Record<string, number>;
}
