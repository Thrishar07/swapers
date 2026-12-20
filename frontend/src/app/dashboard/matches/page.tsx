"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  ArrowLeftRight,
  CheckCircle2,
  MapPin,
  Package,
  RefreshCw,
  Repeat2,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { CONDITION_LABELS } from "@/lib/constants";
import { formatApproxValue } from "@/lib/utils";
import type { DirectMatch, MatchRecomputeResponse } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ProposeSwapModal } from "@/components/trades/propose-swap-modal";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

function ListingMini({
  label,
  title,
  image,
  city,
  condition,
  value,
  currency,
  href,
}: {
  label: string;
  title: string;
  image?: string;
  city: string;
  condition: string;
  value: number | null;
  currency: string;
  href: string;
}) {
  return (
    <Link
      href={href}
      className="flex items-center gap-3.5 rounded-2xl border border-border bg-background p-3 hover:border-primary/40 transition-colors min-w-0"
    >
      <div className="h-18 w-20 shrink-0 overflow-hidden rounded-xl bg-muted">
        {image ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={image} alt={title} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-muted-foreground">
            <Package className="h-5 w-5 opacity-45" />
          </div>
        )}
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          {label}
        </p>
        <p className="font-heading text-sm font-bold text-foreground truncate">{title}</p>
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-muted-foreground">
          <span>{CONDITION_LABELS[condition] || condition}</span>
          <span>{formatApproxValue(value, currency)}</span>
          <span className="inline-flex items-center gap-0.5">
            <MapPin className="h-3 w-3" /> {city}
          </span>
        </div>
      </div>
    </Link>
  );
}

export default function DirectMatchesPage() {
  const { user, session, loading: authLoading } = useAuth();
  const [matches, setMatches] = useState<DirectMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [selectedMatch, setSelectedMatch] = useState<DirectMatch | null>(null);

  const loadMatches = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<DirectMatch[]>("/matches/direct", {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setMatches(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load direct matches.");
    } finally {
      setLoading(false);
    }
  }, [session?.access_token]);

  useEffect(() => {
    if (authLoading) return;
    if (!user || !session?.access_token) {
      setLoading(false);
      return;
    }
    loadMatches();
  }, [authLoading, user, session?.access_token, loadMatches]);

  const handleRefresh = async () => {
    if (!session?.access_token) return;
    setRefreshing(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<MatchRecomputeResponse>("/matches/direct/recompute", {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
      });
      setMatches(res.items);
      setNotice(
        `Scanned active listings: found ${res.matches_found} mutual match${
          res.matches_found === 1 ? "" : "es"
        }${res.notifications_created > 0 ? ` (${res.notifications_created} new alert)` : ""}.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to refresh matches.");
    } finally {
      setRefreshing(false);
    }
  };

  if (!authLoading && !user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Direct Barter Matches</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to discover mutual 1-to-1 barter recommendations tailored to your listings.
        </p>
        <Link href="/login?next=/dashboard/matches">
          <Button>Sign in</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to dashboard
      </Link>

      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
            Direct barter matches
          </h1>
          <p className="text-sm text-muted-foreground">
            Ranked mutual 1-to-1 swaps scored with TF-IDF similarity, Haversine distance, and
            geometric-mean fairness.
          </p>
        </div>
        <Button
          variant="outline"
          onClick={handleRefresh}
          disabled={refreshing || loading}
          id="refresh-matches-btn"
        >
          <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Scanning..." : "Refresh matches"}
        </Button>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-primary">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-52 w-full rounded-2xl" />
          <Skeleton className="h-52 w-full rounded-2xl" />
        </div>
      ) : matches.length === 0 ? (
        <Card className="p-12 text-center space-y-4 border-dashed">
          <Repeat2 className="mx-auto h-10 w-10 text-muted-foreground/50" />
          <div className="space-y-1">
            <h2 className="font-heading text-xl font-bold text-foreground">
              No mutual matches yet
            </h2>
            <p className="mx-auto max-w-md text-sm text-muted-foreground">
              Add clear &ldquo;looking for&rdquo; preferences to your active listings so our engine
              can pair you with compatible traders.
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3">
            <Link href="/listings/new">
              <Button>List an item</Button>
            </Link>
            <Link href="/marketplace">
              <Button variant="outline">Browse marketplace</Button>
            </Link>
          </div>
        </Card>
      ) : (
        <div className="space-y-5">
          {matches.map((match) => {
            const pct = Math.round(match.mutual_score * 100);
            const fwdPct = Math.round(match.forward_score * 100);
            const revPct = Math.round(match.reverse_score * 100);
            const srcImg =
              match.source_listing.images.find((i) => i.is_primary)?.public_url ||
              match.source_listing.images[0]?.public_url;
            const tgtImg =
              match.target_listing.images.find((i) => i.is_primary)?.public_url ||
              match.target_listing.images[0]?.public_url;

            return (
              <Card key={match.id} className="p-5 sm:p-6 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-primary px-3 py-1 font-heading text-sm font-bold text-primary-foreground">
                      {pct}% mutual match
                    </span>
                    <Badge variant="sage">You → Them: {fwdPct}%</Badge>
                    <Badge variant="accent">Them → You: {revPct}%</Badge>
                    {typeof match.explanation?.distance_km === "number" && (
                      <Badge variant="outline">{match.explanation.distance_km.toFixed(1)} km away</Badge>
                    )}
                  </div>
                  <Button
                    size="sm"
                    onClick={() => setSelectedMatch(match)}
                    id={`propose-match-${match.id}`}
                  >
                    <ArrowLeftRight className="h-4 w-4" />
                    Propose swap
                  </Button>
                </div>

                <div className="grid items-center gap-4 md:grid-cols-[1fr_auto_1fr]">
                  <ListingMini
                    label="Your item"
                    title={match.source_listing.title}
                    image={srcImg}
                    city={match.source_listing.city}
                    condition={match.source_listing.condition}
                    value={match.source_listing.approx_value}
                    currency={match.source_listing.currency}
                    href={`/marketplace/${match.source_listing.id}`}
                  />

                  <span className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-sage-soft text-primary">
                    <ArrowLeftRight className="h-4.5 w-4.5" />
                  </span>

                  <ListingMini
                    label={`${match.target_listing.owner?.display_name || "Their"} item`}
                    title={match.target_listing.title}
                    image={tgtImg}
                    city={match.target_listing.city}
                    condition={match.target_listing.condition}
                    value={match.target_listing.approx_value}
                    currency={match.target_listing.currency}
                    href={`/marketplace/${match.target_listing.id}`}
                  />
                </div>

                {/* Human-readable match explanation */}
                <div className="rounded-2xl bg-muted/60 p-4 space-y-2">
                  {match.explanation?.summary && (
                    <p className="text-sm font-medium text-foreground">
                      {match.explanation.summary}
                    </p>
                  )}
                  {match.explanation?.reasons && match.explanation.reasons.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {match.explanation.reasons.map((reason, idx) => (
                        <span
                          key={idx}
                          className="rounded-lg border border-border bg-card px-2.5 py-1 text-xs text-muted-foreground"
                        >
                          {reason}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {selectedMatch && (
        <ProposeSwapModal
          open={true}
          onClose={() => setSelectedMatch(null)}
          targetListing={selectedMatch.target_listing}
          defaultOfferedId={selectedMatch.source_listing_id}
        />
      )}
    </div>
  );
}
