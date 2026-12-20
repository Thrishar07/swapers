"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Bookmark } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Listing } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ItemCard } from "@/components/marketplace/item-card";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/surface";

export default function SavedItemsPage() {
  const { user, session, loading: authLoading } = useAuth();
  const [items, setItems] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (authLoading) return;
    if (!user || !session?.access_token) {
      setLoading(false);
      return;
    }

    let active = true;
    apiFetch<Listing[]>("/saved", { requireAuth: true, accessToken: session.access_token })
      .then((data) => {
        if (active) setItems(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load saved items.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [authLoading, user, session?.access_token]);

  const handleUnsave = async (listingId: string) => {
    await apiFetch(`/saved/${listingId}`, {
      method: "DELETE",
      requireAuth: true,
      accessToken: session?.access_token,
    });
    setItems((prev) => prev.filter((item) => item.id !== listingId));
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to dashboard
      </Link>

      <div className="space-y-1">
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
          Saved items
        </h1>
        <p className="text-sm text-muted-foreground">
          Items you&apos;ve bookmarked to revisit or propose a swap for later.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-72 rounded-2xl" />
          <Skeleton className="h-72 rounded-2xl" />
        </div>
      ) : items.length === 0 ? (
        <Card className="p-12 text-center space-y-4 border-dashed">
          <Bookmark className="mx-auto h-9 w-9 text-muted-foreground/50" />
          <h2 className="font-heading text-lg font-bold">No saved items yet</h2>
          <p className="text-sm text-muted-foreground">
            Tap the bookmark icon on any marketplace listing to keep track of it here.
          </p>
          <Link href="/marketplace">
            <Button>Explore marketplace</Button>
          </Link>
        </Card>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {items.map((item) => (
            <ItemCard
              key={item.id}
              listing={item}
              onToggleSave={() => handleUnsave(item.id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
