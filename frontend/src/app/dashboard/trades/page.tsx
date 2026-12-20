"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, ArrowLeftRight, ChevronRight } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { formatRelativeDate } from "@/lib/utils";
import type { Trade, TradeStatus } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

const TABS = [
  { key: "all", label: "All" },
  { key: "incoming", label: "Incoming" },
  { key: "outgoing", label: "Outgoing" },
  { key: "confirmed", label: "Confirmed" },
  { key: "completed", label: "Completed" },
  { key: "cancelled", label: "Cancelled" },
] as const;

type TabKey = (typeof TABS)[number]["key"];

function statusBadgeVariant(status: TradeStatus): "default" | "sage" | "accent" | "outline" | "destructive" {
  switch (status) {
    case "confirmed":
    case "completed":
      return "sage";
    case "pending":
    case "negotiating":
      return "accent";
    case "cancelled":
    case "expired":
      return "outline";
    default:
      return "default";
  }
}

export default function TradesListPage() {
  const { user, session, loading: authLoading } = useAuth();
  const [tab, setTab] = useState<TabKey>("all");
  const [trades, setTrades] = useState<Trade[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTrades = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (tab === "incoming" || tab === "outgoing") {
        params.set("role", tab);
      } else if (tab !== "all") {
        params.set("status", tab);
      }
      const query = params.toString();
      const data = await apiFetch<Trade[]>(`/trades${query ? `?${query}` : ""}`, {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setTrades(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load your trades.");
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, tab]);

  useEffect(() => {
    if (authLoading) return;
    if (!user || !session?.access_token) {
      setLoading(false);
      return;
    }
    loadTrades();
  }, [authLoading, user, session?.access_token, loadTrades]);

  if (!authLoading && !user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Your Trades</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to review incoming requests, negotiate counter-offers, and confirm completed swaps.
        </p>
        <Link href="/login?next=/dashboard/trades">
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
            Trade requests
          </h1>
          <p className="text-sm text-muted-foreground">
            Track incoming proposals, counter-offers, confirmed reservations, and completed swaps.
          </p>
        </div>
        <Link href="/dashboard/matches">
          <Button variant="outline">Find matches</Button>
        </Link>
      </div>

      {/* Filter tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
              tab === t.key
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-foreground hover:bg-[#e5e2d8]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-28 w-full rounded-2xl" />
          <Skeleton className="h-28 w-full rounded-2xl" />
        </div>
      ) : trades.length === 0 ? (
        <Card className="p-12 text-center space-y-4 border-dashed">
          <ArrowLeftRight className="mx-auto h-9 w-9 text-muted-foreground/50" />
          <div className="space-y-1">
            <h2 className="font-heading text-lg font-bold text-foreground">
              No trades in this view
            </h2>
            <p className="text-sm text-muted-foreground">
              Browse the marketplace or check your direct matches to propose your first swap.
            </p>
          </div>
          <div className="flex justify-center gap-3">
            <Link href="/dashboard/matches">
              <Button>View direct matches</Button>
            </Link>
            <Link href="/marketplace">
              <Button variant="outline">Browse marketplace</Button>
            </Link>
          </div>
        </Card>
      ) : (
        <div className="space-y-3">
          {trades.map((trade) => {
            const isInitiator = user?.id === trade.initiator_id;
            const partner = isInitiator ? trade.responder : trade.initiator;
            const activeItems = trade.items.filter((i) => i.is_active);
            const myItems = activeItems.filter((i) => i.from_user_id === user?.id);
            const theirItems = activeItems.filter((i) => i.from_user_id !== user?.id);
            const isMyTurn =
              (trade.status === "pending" || trade.status === "negotiating") &&
              trade.current_turn_user_id === user?.id;

            return (
              <Link key={trade.id} href={`/dashboard/trades/${trade.id}`} className="block">
                <Card className="p-5 transition-all hover:border-primary/40 hover:shadow-sm">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="space-y-2 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={statusBadgeVariant(trade.status)}>
                          {trade.status}
                        </Badge>
                        {isMyTurn && (
                          <Badge className="bg-primary text-primary-foreground">Your turn</Badge>
                        )}
                        <span className="text-xs text-muted-foreground">
                          {isInitiator ? "Outgoing" : "Incoming"} · with{" "}
                          <strong className="text-foreground">
                            {partner?.display_name || "Member"}
                          </strong>
                        </span>
                        <span className="text-xs text-muted-foreground">
                          · {formatRelativeDate(trade.updated_at)}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 text-sm text-foreground">
                        <span className="font-medium truncate max-w-xs">
                          {myItems.map((i) => i.listing?.title || "Item").join(", ") || "Your item"}
                        </span>
                        <ArrowLeftRight className="h-3.5 w-3.5 shrink-0 text-accent" />
                        <span className="font-medium truncate max-w-xs">
                          {theirItems.map((i) => i.listing?.title || "Item").join(", ") || "Their item"}
                        </span>
                      </div>
                    </div>

                    <ChevronRight className="hidden sm:block h-5 w-5 shrink-0 text-muted-foreground" />
                  </div>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
