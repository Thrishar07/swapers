"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Calendar, MapPin, ShieldCheck, Star } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Listing, ProfilePublic } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ItemCard } from "@/components/marketplace/item-card";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function UserProfilePage() {
  const params = useParams<{ id: string }>();
  const { session } = useAuth();
  const [profile, setProfile] = useState<ProfilePublic | null>(null);
  const [listings, setListings] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<ProfilePublic>(`/profiles/${params.id}`),
      apiFetch<Listing[]>(`/profiles/${params.id}/listings`, {
        accessToken: session?.access_token,
      }),
    ])
      .then(([prof, items]) => {
        if (!active) return;
        setProfile(prof);
        setListings(items);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Could not load user profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [params.id, session?.access_token]);

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
        <Skeleton className="h-36 w-full rounded-3xl" />
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <Skeleton className="h-72 rounded-2xl" />
          <Skeleton className="h-72 rounded-2xl" />
        </div>
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-3">
        <h1 className="font-heading text-2xl font-bold">Profile unavailable</h1>
        <p className="text-sm text-muted-foreground">{error || "User not found."}</p>
        <Link href="/marketplace" className="text-sm font-medium text-primary hover:underline">
          ← Back to marketplace
        </Link>
      </div>
    );
  }

  const joined = new Date(profile.created_at).toLocaleDateString("en-IN", {
    month: "short",
    year: "numeric",
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <Link
        href="/marketplace"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to marketplace
      </Link>

      <Card className="p-6 sm:p-8 flex flex-col sm:flex-row sm:items-center gap-6">
        {profile.avatar_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={profile.avatar_url}
            alt={profile.display_name}
            className="h-20 w-20 rounded-full object-cover border border-border shrink-0"
          />
        ) : (
          <span className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full bg-sage-soft font-heading text-2xl font-bold text-primary">
            {profile.display_name.slice(0, 1).toUpperCase()}
          </span>
        )}

        <div className="flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-heading text-2xl sm:text-3xl font-bold text-foreground">
              {profile.display_name}
            </h1>
            {profile.phone_verified && (
              <Badge variant="sage">
                <ShieldCheck className="h-3.5 w-3.5" /> Verified
              </Badge>
            )}
          </div>
          {profile.bio && (
            <p className="max-w-2xl text-sm text-muted-foreground leading-relaxed">{profile.bio}</p>
          )}
          <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-muted-foreground">
            {profile.city && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" /> {profile.city}
              </span>
            )}
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5" /> Joined {joined}
            </span>
            <span className="inline-flex items-center gap-1 font-medium text-foreground">
              <Star className="h-3.5 w-3.5 fill-accent text-accent" />
              {Number(profile.reputation_score) > 0
                ? `${Number(profile.reputation_score).toFixed(1)} rating`
                : "New swaper"}
            </span>
            <span>{profile.completed_trades_count} completed swaps</span>
          </div>
        </div>
      </Card>

      <div className="space-y-4">
        <h2 className="font-heading text-xl font-bold text-foreground">
          Active listings ({listings.length})
        </h2>
        {listings.length === 0 ? (
          <Card className="p-10 text-center text-sm text-muted-foreground">
            This member doesn&apos;t have any active items right now.
          </Card>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {listings.map((item) => (
              <ItemCard key={item.id} listing={item} showSave={false} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
