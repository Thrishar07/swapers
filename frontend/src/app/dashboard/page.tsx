"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeftRight, Bookmark, Package, Plus, Repeat2, Settings } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { DirectMatch, Listing, Trade } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ItemCard } from "@/components/marketplace/item-card";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function DashboardPage() {
  const { user, session, profile, loading: authLoading } = useAuth();
  const [myListings, setMyListings] = useState<Listing[]>([]);
  const [savedCount, setSavedCount] = useState(0);
  const [matchCount, setMatchCount] = useState(0);
  const [activeTradesCount, setActiveTradesCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (authLoading) return;
    if (!user || !session?.access_token) {
      setLoading(false);
      return;
    }

    let active = true;
    Promise.all([
      apiFetch<Listing[]>("/listings/me", { requireAuth: true, accessToken: session.access_token }),
      apiFetch<Listing[]>("/saved", { requireAuth: true, accessToken: session.access_token }),
      apiFetch<DirectMatch[]>("/matches/direct", { requireAuth: true, accessToken: session.access_token }),
      apiFetch<Trade[]>("/trades", { requireAuth: true, accessToken: session.access_token }),
    ])
      .then(([mine, saved, matches, trades]) => {
        if (!active) return;
        setMyListings(mine);
        setSavedCount(saved.length);
        setMatchCount(matches.length);
        setActiveTradesCount(
          trades.filter((t) => ["pending", "negotiating", "confirmed"].includes(t.status)).length
        );
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Could not load your dashboard.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [authLoading, user, session?.access_token]);

  if (!authLoading && !user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Your Swapers Dashboard</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to manage your items, saved finds, direct matches, and active trades.
        </p>
        <div className="flex justify-center gap-3">
          <Link href="/login?next=/dashboard">
            <Button>Sign in</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline">Create account</Button>
          </Link>
        </div>
      </div>
    );
  }

  const activeCount = myListings.filter((i) => i.status === "available").length;

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
            Welcome, {profile?.display_name || user?.email?.split("@")[0] || "Swaper"}
          </h1>
          <p className="text-sm text-muted-foreground">
            Manage your listings, direct matches, trade negotiations, and bookmarks.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/dashboard/cycles">
            <Button variant="outline" size="sm">Cycles</Button>
          </Link>
          <Link href="/dashboard/messages">
            <Button variant="outline" size="sm">Messages</Button>
          </Link>
          <Link href="/dashboard/notifications">
            <Button variant="outline" size="sm">Alerts</Button>
          </Link>
          <Link href="/dashboard/settings">
            <Button variant="outline" size="sm">
              <Settings className="h-4 w-4" /> Edit profile
            </Button>
          </Link>
          <Link href="/listings/new">
            <Button size="sm">
              <Plus className="h-4 w-4" /> List an item
            </Button>
          </Link>
        </div>
      </div>

      {/* Overview Stats */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5 flex items-center gap-4">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-sage-soft text-primary">
            <Package className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs font-medium text-muted-foreground">Active listings</p>
            <p className="font-heading text-2xl font-bold text-foreground">{activeCount}</p>
          </div>
        </Card>

        <Link href="/dashboard/matches">
          <Card className="p-5 flex items-center gap-4 hover:border-primary/40 transition-colors">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-sage-soft text-primary">
              <Repeat2 className="h-5 w-5" />
            </span>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Direct matches</p>
              <p className="font-heading text-2xl font-bold text-foreground">{matchCount}</p>
            </div>
          </Card>
        </Link>

        <Link href="/dashboard/trades">
          <Card className="p-5 flex items-center gap-4 hover:border-primary/40 transition-colors">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent-soft text-accent">
              <ArrowLeftRight className="h-5 w-5" />
            </span>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Active trades</p>
              <p className="font-heading text-2xl font-bold text-foreground">{activeTradesCount}</p>
            </div>
          </Card>
        </Link>

        <Link href="/dashboard/saved">
          <Card className="p-5 flex items-center gap-4 hover:border-primary/40 transition-colors">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-muted text-foreground">
              <Bookmark className="h-5 w-5" />
            </span>
            <div>
              <p className="text-xs font-medium text-muted-foreground">Saved items</p>
              <p className="font-heading text-2xl font-bold text-foreground">{savedCount}</p>
            </div>
          </Card>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {/* My Listings */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-heading text-xl font-bold text-foreground">My listings</h2>
          <div className="flex items-center gap-4 text-xs font-semibold text-primary">
            <Link href="/dashboard/matches" className="hover:underline">
              View matches →
            </Link>
            <Link href="/dashboard/trades" className="hover:underline">
              View trades →
            </Link>
          </div>
        </div>

        {loading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            <Skeleton className="h-72 rounded-2xl" />
            <Skeleton className="h-72 rounded-2xl" />
            <Skeleton className="h-72 rounded-2xl" />
          </div>
        ) : myListings.length === 0 ? (
          <Card className="p-12 text-center space-y-4 border-dashed">
            <h3 className="font-heading text-lg font-bold text-foreground">
              You haven&apos;t listed anything yet
            </h3>
            <p className="mx-auto max-w-md text-sm text-muted-foreground">
              Post your first unused item and tell Swapers what you&apos;d like in exchange.
            </p>
            <Link href="/listings/new">
              <Button>
                <Plus className="h-4 w-4" /> Create first listing
              </Button>
            </Link>
          </Card>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {myListings.map((item) => (
              <div key={item.id} className="space-y-2">
                <ItemCard listing={item} showSave={false} />
                <div className="flex items-center justify-between px-1 text-xs">
                  <Badge variant={item.status === "available" ? "sage" : "outline"}>
                    {item.status}
                  </Badge>
                  <Link
                    href={`/listings/${item.id}/edit`}
                    className="font-medium text-primary hover:underline"
                  >
                    Edit listing
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
