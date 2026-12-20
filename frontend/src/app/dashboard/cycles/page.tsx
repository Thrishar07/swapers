"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, ChevronRight, Repeat2, Sparkles } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { BarterCycle, CycleDiscoverResponse } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { CycleGraph } from "@/components/cycles/cycle-graph";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function CyclesPage() {
  const { user, session, loading: authLoading } = useAuth();
  const [cycles, setCycles] = useState<BarterCycle[]>([]);
  const [loading, setLoading] = useState(true);
  const [discovering, setDiscovering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadCycles = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<BarterCycle[]>("/cycles", {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setCycles(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load barter cycles.");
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
    loadCycles();
  }, [authLoading, user, session?.access_token, loadCycles]);

  const handleDiscover = async () => {
    if (!session?.access_token) return;
    setDiscovering(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<CycleDiscoverResponse>("/cycles/discover", {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
      });
      setCycles(res.items);
      setNotice(
        `NetworkX scanned available items: ${res.cycles_found} cycle${
          res.cycles_found === 1 ? "" : "s"
        } active (${res.new_cycles_saved} newly discovered).`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cycle discovery failed.");
    } finally {
      setDiscovering(false);
    }
  };

  if (!authLoading && !user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Multi-Person Barter Cycles</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to run NetworkX cycle discovery and find 3–5 person swap chains closing the loop.
        </p>
        <Link href="/login?next=/dashboard/cycles">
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
            Multi-person barter cycles
          </h1>
          <p className="text-sm text-muted-foreground">
            Graph-based 3–5 participant exchanges discovered with NetworkX — confirmed only when
            everyone approves.
          </p>
        </div>
        <Button onClick={handleDiscover} disabled={discovering || loading} id="discover-cycles-btn">
          <Sparkles className={`h-4 w-4 ${discovering ? "animate-pulse" : ""}`} />
          {discovering ? "Searching graph..." : "Discover cycles"}
        </Button>
      </div>

      {notice && (
        <div className="rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-primary">
          {notice}
        </div>
      )}
      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <Skeleton className="h-72 rounded-2xl" />
      ) : cycles.length === 0 ? (
        <Card className="p-12 text-center space-y-4 border-dashed">
          <Repeat2 className="mx-auto h-10 w-10 text-muted-foreground/50" />
          <div className="space-y-1">
            <h2 className="font-heading text-xl font-bold">No cycles discovered yet</h2>
            <p className="mx-auto max-w-md text-sm text-muted-foreground">
              Click <strong>Discover cycles</strong> to search the live exchange graph for 3–5
              person loops involving your active items.
            </p>
          </div>
          <Button onClick={handleDiscover} disabled={discovering}>
            Run NetworkX discovery
          </Button>
        </Card>
      ) : (
        <div className="space-y-6">
          {cycles.map((cycle) => (
            <Card key={cycle.id} className="p-5 sm:p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="sage">{cycle.cycle_length}-person cycle</Badge>
                  <Badge className="bg-primary text-primary-foreground">
                    {Math.round(cycle.overall_score * 100)}% fit
                  </Badge>
                  <Badge variant={cycle.status === "confirmed" || cycle.status === "completed" ? "sage" : "accent"}>
                    {cycle.status.replace("_", " ")}
                  </Badge>
                </div>
                <Link href={`/dashboard/cycles/${cycle.id}`}>
                  <Button size="sm" variant="outline">
                    View &amp; manage <ChevronRight className="h-4 w-4" />
                  </Button>
                </Link>
              </div>

              {cycle.explanation?.summary && (
                <p className="text-sm font-medium text-foreground">{cycle.explanation.summary}</p>
              )}

              <CycleGraph participants={cycle.participants} currentUserId={user?.id} />
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
