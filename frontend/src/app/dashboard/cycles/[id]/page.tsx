"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  MessageSquare,
  ShieldCheck,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { BarterCycle, Conversation } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { CycleGraph } from "@/components/cycles/cycle-graph";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function CycleDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, session, loading: authLoading } = useAuth();
  const [cycle, setCycle] = useState<BarterCycle | null>(null);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadCycle = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<BarterCycle>(`/cycles/${params.id}`, {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setCycle(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load cycle.");
    } finally {
      setLoading(false);
    }
  }, [params.id, session?.access_token]);

  useEffect(() => {
    if (authLoading) return;
    if (!user || !session?.access_token) {
      setLoading(false);
      return;
    }
    loadCycle();
  }, [authLoading, user, session?.access_token, loadCycle]);

  const act = async (path: string, body?: object, msg?: string) => {
    if (!cycle || !session?.access_token) return;
    setActing(path);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiFetch<BarterCycle>(`/cycles/${cycle.id}${path}`, {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: body ? JSON.stringify(body) : undefined,
      });
      setCycle(updated);
      if (msg) setNotice(msg);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    } finally {
      setActing(null);
    }
  };

  const openGroupChat = async () => {
    if (!cycle || !session?.access_token) return;
    try {
      const conv = await apiFetch<Conversation>("/conversations", {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({ conversation_type: "cycle", cycle_id: cycle.id }),
      });
      router.push(`/dashboard/messages?c=${conv.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not open group chat.");
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 space-y-6">
        <Skeleton className="h-80 rounded-2xl" />
      </div>
    );
  }

  if (!cycle) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Cycle unavailable</h1>
        <p className="text-sm text-muted-foreground">{error || "Not found."}</p>
        <Link href="/dashboard/cycles">
          <Button variant="outline">Back to cycles</Button>
        </Link>
      </div>
    );
  }

  const me = cycle.participants.find((p) => p.user_id === user?.id);

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/dashboard/cycles"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to cycles
      </Link>

      <Card className="p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="sage">{cycle.cycle_length}-person cycle</Badge>
              <Badge variant={cycle.status === "confirmed" || cycle.status === "completed" ? "sage" : "accent"}>
                {cycle.status.replace("_", " ")}
              </Badge>
              <Badge className="bg-primary text-primary-foreground">
                {Math.round(cycle.overall_score * 100)}% overall fit
              </Badge>
            </div>
            <h1 className="font-heading text-2xl font-bold text-foreground">
              Multi-Person Swap Cycle
            </h1>
            {cycle.expires_at && cycle.status === "pending_approvals" && (
              <p className="text-xs text-muted-foreground">
                Approval window expires {new Date(cycle.expires_at).toLocaleString()}
              </p>
            )}
          </div>
          <Button variant="outline" size="sm" onClick={openGroupChat}>
            <MessageSquare className="h-4 w-4" /> Group discussion
          </Button>
        </div>

        <CycleGraph participants={cycle.participants} currentUserId={user?.id} />

        <div className="grid gap-3 sm:grid-cols-4">
          <div className="rounded-xl bg-muted/65 p-3">
            <p className="text-[11px] text-muted-foreground">Weakest hop</p>
            <p className="font-heading text-lg font-bold">{Math.round(cycle.min_edge_score * 100)}%</p>
          </div>
          <div className="rounded-xl bg-muted/65 p-3">
            <p className="text-[11px] text-muted-foreground">Average fit</p>
            <p className="font-heading text-lg font-bold">{Math.round(cycle.avg_edge_score * 100)}%</p>
          </div>
          <div className="rounded-xl bg-muted/65 p-3">
            <p className="text-[11px] text-muted-foreground">Value balance</p>
            <p className="font-heading text-lg font-bold">{Math.round(cycle.value_fairness_score * 100)}%</p>
          </div>
          <div className="rounded-xl bg-muted/65 p-3">
            <p className="text-[11px] text-muted-foreground">Max distance</p>
            <p className="font-heading text-lg font-bold">
              {cycle.max_distance_km !== null ? `${cycle.max_distance_km.toFixed(1)} km` : "Same city"}
            </p>
          </div>
        </div>
      </Card>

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

      {/* Actions */}
      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          {cycle.status === "suggested" && (
            <Button
              size="lg"
              disabled={acting !== null}
              onClick={() => act("/initiate", undefined, "Invitations sent to all participants!")}
            >
              Initiate &amp; invite all {cycle.cycle_length} participants
            </Button>
          )}

          {cycle.status === "pending_approvals" && me?.decision === "pending" && (
            <>
              <Button
                size="lg"
                disabled={acting !== null}
                onClick={() =>
                  act("/respond", { decision: "accepted" }, "Decision recorded! Items reserve once everyone accepts.")
                }
              >
                Accept my swap hop
              </Button>
              <Button
                variant="outline"
                disabled={acting !== null}
                className="text-destructive border-destructive/30 hover:bg-destructive-soft"
                onClick={() => act("/respond", { decision: "rejected" }, "Cycle declined.")}
              >
                Decline cycle
              </Button>
            </>
          )}

          {cycle.status === "confirmed" && !me?.handoff_confirmed && (
            <Button
              size="lg"
              disabled={acting !== null}
              onClick={() => act("/confirm-handoff", undefined, "Handoff confirmed!")}
            >
              Confirm my handoff completed
            </Button>
          )}

          {["suggested", "pending_approvals", "confirmed"].includes(cycle.status) && (
            <Button
              variant="ghost"
              disabled={acting !== null}
              className="text-destructive hover:bg-destructive-soft"
              onClick={() => act("/cancel", undefined, "Cycle cancelled and any reservations released.")}
            >
              Cancel cycle
            </Button>
          )}
        </div>

        <div className="flex items-start gap-2 rounded-xl bg-sage-soft/75 px-4 py-3 text-xs text-primary">
          <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5" />
          <span>
            Unanimous approval is strictly required. No items are reserved until every participant
            clicks accept.
          </span>
        </div>
      </Card>

      {/* Participant Roster */}
      <Card className="p-6 space-y-4">
        <h2 className="font-heading text-lg font-bold">Participant roster &amp; hops</h2>
        <div className="space-y-3">
          {cycle.participants.map((p) => (
            <div
              key={p.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-border bg-background p-4"
            >
              <div className="space-y-1">
                <p className="text-sm font-bold text-foreground">
                  {p.user?.display_name || "Member"}
                  {p.user_id === user?.id ? " (You)" : ""}
                </p>
                <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                  <span>Gives <strong className="text-foreground">{p.offered_listing?.title || "Item"}</strong></span>
                  <ArrowRight className="h-3 w-3 text-accent" />
                  <span>Receives <strong className="text-foreground">{p.receives_listing?.title || "Item"}</strong></span>
                </p>
                {p.edge_reason && <p className="text-[11px] text-muted-foreground">{p.edge_reason}</p>}
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={p.decision === "accepted" ? "sage" : p.decision === "rejected" ? "destructive" : "outline"}>
                  {p.decision}
                </Badge>
                {cycle.status === "confirmed" || cycle.status === "completed" ? (
                  <Badge variant={p.handoff_confirmed ? "sage" : "outline"}>
                    {p.handoff_confirmed ? "Handoff done" : "Pending handoff"}
                  </Badge>
                ) : null}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
