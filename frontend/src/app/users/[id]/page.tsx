"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Ban,
  Calendar,
  Flag,
  MapPin,
  MessageSquare,
  ShieldCheck,
  Star,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Conversation, Listing, ProfilePublic, Review } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ItemCard } from "@/components/marketplace/item-card";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function UserProfilePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, session } = useAuth();
  const [profile, setProfile] = useState<ProfilePublic | null>(null);
  const [listings, setListings] = useState<Listing[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<ProfilePublic>(`/profiles/${params.id}`),
      apiFetch<Listing[]>(`/profiles/${params.id}/listings`, {
        accessToken: session?.access_token,
      }),
      apiFetch<Review[]>(`/profiles/${params.id}/reviews`),
    ])
      .then(([prof, items, revs]) => {
        if (!active) return;
        setProfile(prof);
        setListings(items);
        setReviews(revs);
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

  const handleMessage = async () => {
    if (!user || !session?.access_token) {
      router.push(`/login?next=/users/${params.id}`);
      return;
    }
    try {
      const conv = await apiFetch<Conversation>("/conversations", {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({ conversation_type: "direct", recipient_id: params.id }),
      });
      router.push(`/dashboard/messages?c=${conv.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start conversation.");
    }
  };

  const handleBlock = async () => {
    if (!user || !session?.access_token) {
      router.push(`/login?next=/users/${params.id}`);
      return;
    }
    if (!window.confirm("Block this user? They will be hidden from your matches and messaging.")) return;
    try {
      await apiFetch(`/blocks/${params.id}`, {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
      });
      setNotice("User blocked.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not block user.");
    }
  };

  const handleReport = async () => {
    if (!user || !session?.access_token) {
      router.push(`/login?next=/users/${params.id}`);
      return;
    }
    const reason = window.prompt("Why are you reporting this user?");
    if (!reason || reason.trim().length < 3) return;
    try {
      await apiFetch("/reports", {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({
          target_type: "user",
          target_id: params.id,
          reason: reason.trim(),
        }),
      });
      setNotice("Report submitted for moderation review.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit report.");
    }
  };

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
  const isMe = user?.id === profile.id;

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <Link
        href="/marketplace"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to marketplace
      </Link>

      {notice && (
        <div className="rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-primary">
          {notice}
        </div>
      )}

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

        {!isMe && (
          <div className="flex flex-wrap gap-2 shrink-0">
            <Button size="sm" onClick={handleMessage}>
              <MessageSquare className="h-4 w-4" /> Message
            </Button>
            <Button size="sm" variant="outline" onClick={handleReport}>
              <Flag className="h-3.5 w-3.5" /> Report
            </Button>
            <Button size="sm" variant="ghost" className="text-destructive" onClick={handleBlock}>
              <Ban className="h-3.5 w-3.5" /> Block
            </Button>
          </div>
        )}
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

      {/* Reviews */}
      <div className="space-y-4">
        <h2 className="font-heading text-xl font-bold text-foreground">
          Reviews ({reviews.length})
        </h2>
        {reviews.length === 0 ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">
            No reviews yet — ratings appear after completed swaps.
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {reviews.map((r) => (
              <Card key={r.id} className="p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-heading text-sm font-bold text-foreground">
                    {r.reviewer?.display_name || "Member"}
                  </span>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-accent">
                    <Star className="h-3.5 w-3.5 fill-accent" /> {r.rating}/5
                  </span>
                </div>
                {r.comment && <p className="text-sm text-muted-foreground">{r.comment}</p>}
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
