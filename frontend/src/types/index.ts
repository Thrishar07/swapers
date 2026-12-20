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
