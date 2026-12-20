"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowLeftRight,
  CheckCircle2,
  Clock,
  MapPin,
  MessageSquare,
  Package,
  ShieldCheck,
  Star,
  XCircle,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { CONDITION_LABELS } from "@/lib/constants";
import { formatApproxValue, formatRelativeDate } from "@/lib/utils";
import type { Conversation, Listing, Trade } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ProposeSwapModal } from "@/components/trades/propose-swap-modal";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/form-controls";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

const TIMELINE_STEPS = [
  { key: "pending", label: "Proposed" },
  { key: "negotiating", label: "Negotiating" },
  { key: "confirmed", label: "Confirmed & Reserved" },
  { key: "completed", label: "Completed" },
];

function stepState(current: string, stepKey: string): "done" | "active" | "upcoming" {
  const order = ["pending", "negotiating", "confirmed", "completed"];
  if (current === "cancelled" || current === "expired") return "upcoming";
  const cIdx = order.indexOf(current);
  const sIdx = order.indexOf(stepKey);
  if (cIdx > sIdx) return "done";
  if (cIdx === sIdx) return "active";
  return "upcoming";
}

export default function TradeDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, session, loading: authLoading } = useAuth();

  const [trade, setTrade] = useState<Trade | null>(null);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [counterOpen, setCounterOpen] = useState(false);
  const [meetupInput, setMeetupInput] = useState("");
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);

  const loadTrade = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<Trade>(`/trades/${params.id}`, {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setTrade(data);
      setMeetupInput(data.meetup_location || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load trade details.");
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
    loadTrade();
  }, [authLoading, user, session?.access_token, loadTrade]);

  const runAction = async (
    actionName: "accept" | "reject" | "withdraw" | "cancel" | "complete",
    confirmMsg?: string,
    body?: Record<string, unknown>
  ) => {
    if (!trade || !session?.access_token) return;
    if (confirmMsg && !window.confirm(confirmMsg)) return;
    setActing(actionName);
    setError(null);
    setSuccess(null);
    try {
      const updated = await apiFetch<Trade>(`/trades/${trade.id}/${actionName}`, {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: body ? JSON.stringify(body) : undefined,
      });
      setTrade(updated);
      const messages: Record<string, string> = {
        accept: "Swap confirmed! All items are now reserved for this exchange.",
        reject: "Trade proposal declined.",
        withdraw: "Proposal withdrawn.",
        cancel: "Trade cancelled. Any reserved items have been released back to the marketplace.",
        complete:
          updated.status === "completed"
            ? "Exchange completed! Both items are now marked as traded."
            : "Your handoff confirmation is saved. Waiting for your trade partner to confirm.",
      };
      setSuccess(messages[actionName]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : `Could not ${actionName} trade.`);
    } finally {
      setActing(null);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 space-y-6">
        <Skeleton className="h-24 rounded-2xl" />
        <Skeleton className="h-64 rounded-2xl" />
      </div>
    );
  }

  if (!trade) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Trade unavailable</h1>
        <p className="text-sm text-muted-foreground">{error || "We could not find this trade."}</p>
        <Link href="/dashboard/trades">
          <Button variant="outline">Back to trades</Button>
        </Link>
      </div>
    );
  }

  const isInitiator = user?.id === trade.initiator_id;
  const partner = isInitiator ? trade.responder : trade.initiator;
  const isOpen = trade.status === "pending" || trade.status === "negotiating";
  const isMyTurn = isOpen && trade.current_turn_user_id === user?.id;
  const canWithdraw = isOpen && !isMyTurn;
  const iConfirmedHandoff = isInitiator
    ? trade.initiator_confirmed_handoff
    : trade.responder_confirmed_handoff;
  const partnerConfirmedHandoff = isInitiator
    ? trade.responder_confirmed_handoff
    : trade.initiator_confirmed_handoff;

  const activeItems = trade.items.filter((i) => i.is_active);
  const myItems = activeItems.filter((i) => i.from_user_id === user?.id);
  const theirItems = activeItems.filter((i) => i.from_user_id !== user?.id);

  const counterTargetListing: Listing | undefined = theirItems[0]?.listing ?? undefined;

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/dashboard/trades"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to trades
      </Link>

      {/* Header & Status Timeline */}
      <Card className="p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={trade.status === "confirmed" || trade.status === "completed" ? "sage" : trade.status === "cancelled" ? "outline" : "accent"}>
                {trade.status}
              </Badge>
              {isMyTurn && <Badge className="bg-primary text-primary-foreground">Your turn to respond</Badge>}
              {isOpen && !isMyTurn && (
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <Clock className="h-3.5 w-3.5" /> Waiting for {partner?.display_name || "partner"}
                </span>
              )}
            </div>
            <h1 className="font-heading text-2xl font-bold text-foreground">
              Swap with {partner?.display_name || "Community member"}
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="sm"
              onClick={async () => {
                if (!session?.access_token) return;
                try {
                  const conv = await apiFetch<Conversation>("/conversations", {
                    method: "POST",
                    requireAuth: true,
                    accessToken: session.access_token,
                    body: JSON.stringify({ conversation_type: "trade", trade_id: trade.id }),
                  });
                  router.push(`/dashboard/messages?c=${conv.id}`);
                } catch (err) {
                  setError(err instanceof ApiError ? err.message : "Could not open trade chat.");
                }
              }}
            >
              <MessageSquare className="h-4 w-4" /> Chat
            </Button>
            <span className="text-xs text-muted-foreground">
              Updated {formatRelativeDate(trade.updated_at)}
            </span>
          </div>
        </div>

        {trade.status === "cancelled" || trade.status === "expired" ? (
          <div className="flex items-center gap-2 rounded-xl bg-muted px-4 py-3 text-sm text-muted-foreground">
            <XCircle className="h-4 w-4 shrink-0" />
            <span>This trade is {trade.status}. No items are reserved.</span>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            {TIMELINE_STEPS.map((s) => {
              const state = stepState(trade.status, s.key);
              return (
                <div
                  key={s.key}
                  className={`rounded-xl border px-3 py-2.5 text-xs font-semibold ${
                    state === "done"
                      ? "border-primary/25 bg-sage-soft text-primary"
                      : state === "active"
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-background text-muted-foreground"
                  }`}
                >
                  {s.label}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-center gap-2 rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-primary">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* Current Swap Items */}
      <div className="grid gap-5 md:grid-cols-[1fr_auto_1fr] items-stretch">
        <Card className="p-5 space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            You give ({myItems.length})
          </p>
          <div className="space-y-3">
            {myItems.map((item) => {
              const img =
                item.listing?.images.find((i) => i.is_primary)?.public_url ||
                item.listing?.images[0]?.public_url;
              return (
                <Link
                  key={item.id}
                  href={`/marketplace/${item.listing_id}`}
                  className="flex items-center gap-3 rounded-xl border border-border bg-background p-2.5 hover:border-primary/40 transition-colors"
                >
                  <div className="h-16 w-20 shrink-0 overflow-hidden rounded-lg bg-muted">
                    {img ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={img} alt="" className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                        <Package className="h-5 w-5 opacity-40" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0">
                    <p className="font-heading text-sm font-bold text-foreground truncate">
                      {item.listing?.title || "Item"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {item.listing ? CONDITION_LABELS[item.listing.condition] : ""} ·{" "}
                      {formatApproxValue(item.listing?.approx_value, item.listing?.currency)}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </Card>

        <div className="flex items-center justify-center">
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-sage-soft text-primary border border-border">
            <ArrowLeftRight className="h-5 w-5" />
          </span>
        </div>

        <Card className="p-5 space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            You receive ({theirItems.length})
          </p>
          <div className="space-y-3">
            {theirItems.map((item) => {
              const img =
                item.listing?.images.find((i) => i.is_primary)?.public_url ||
                item.listing?.images[0]?.public_url;
              return (
                <Link
                  key={item.id}
                  href={`/marketplace/${item.listing_id}`}
                  className="flex items-center gap-3 rounded-xl border border-border bg-background p-2.5 hover:border-primary/40 transition-colors"
                >
                  <div className="h-16 w-20 shrink-0 overflow-hidden rounded-lg bg-muted">
                    {img ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={img} alt="" className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                        <Package className="h-5 w-5 opacity-40" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0">
                    <p className="font-heading text-sm font-bold text-foreground truncate">
                      {item.listing?.title || "Item"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {item.listing ? CONDITION_LABELS[item.listing.condition] : ""} ·{" "}
                      {formatApproxValue(item.listing?.approx_value, item.listing?.currency)}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </Card>
      </div>

      {/* Action Panel */}
      {(isOpen || trade.status === "confirmed") && (
        <Card className="p-6 space-y-4">
          {trade.status === "confirmed" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <Badge variant={iConfirmedHandoff ? "sage" : "outline"}>
                  You: {iConfirmedHandoff ? "Handoff confirmed" : "Pending handoff"}
                </Badge>
                <Badge variant={partnerConfirmedHandoff ? "sage" : "outline"}>
                  {partner?.display_name || "Partner"}:{" "}
                  {partnerConfirmedHandoff ? "Handoff confirmed" : "Pending handoff"}
                </Badge>
              </div>
              <div className="max-w-md space-y-1.5">
                <Label htmlFor="meetup-loc-input">Agreed public meetup location</Label>
                <div className="relative">
                  <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    id="meetup-loc-input"
                    value={meetupInput}
                    onChange={(e) => setMeetupInput(e.target.value)}
                    placeholder="e.g., Third Wave Coffee, Indiranagar"
                    className="pl-9"
                  />
                </div>
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3">
            {isMyTurn && (
              <>
                <Button
                  size="lg"
                  disabled={acting !== null}
                  onClick={() =>
                    runAction(
                      "accept",
                      "Accept this offer and reserve all involved items exclusively for this swap?"
                    )
                  }
                  id="trade-accept-btn"
                >
                  {acting === "accept" ? "Confirming..." : "Accept & reserve items"}
                </Button>
                {counterTargetListing && (
                  <Button
                    variant="outline"
                    size="lg"
                    disabled={acting !== null}
                    onClick={() => setCounterOpen(true)}
                    id="trade-counter-btn"
                  >
                    Counter-offer
                  </Button>
                )}
                <Button
                  variant="ghost"
                  disabled={acting !== null}
                  className="text-destructive hover:bg-destructive-soft"
                  onClick={() => runAction("reject", "Decline this swap proposal?")}
                  id="trade-reject-btn"
                >
                  Reject
                </Button>
              </>
            )}

            {canWithdraw && (
              <Button
                variant="outline"
                disabled={acting !== null}
                onClick={() => runAction("withdraw", "Withdraw your open swap proposal?")}
                id="trade-withdraw-btn"
              >
                Withdraw proposal
              </Button>
            )}

            {trade.status === "confirmed" && (
              <>
                {!iConfirmedHandoff && (
                  <Button
                    size="lg"
                    disabled={acting !== null}
                    onClick={() =>
                      runAction(
                        "complete",
                        "Confirm that you have inspected the item and completed the in-person handoff?",
                        { meetup_location: meetupInput.trim() || null }
                      )
                    }
                    id="trade-complete-btn"
                  >
                    {acting === "complete" ? "Confirming..." : "Confirm handoff completed"}
                  </Button>
                )}
                <Button
                  variant="outline"
                  disabled={acting !== null}
                  className="text-destructive border-destructive/30 hover:bg-destructive-soft"
                  onClick={() =>
                    runAction(
                      "cancel",
                      "Cancel this confirmed trade and release all reserved items back to the marketplace?"
                    )
                  }
                  id="trade-cancel-btn"
                >
                  Cancel trade
                </Button>
              </>
            )}
          </div>

          <div className="flex items-start gap-2.5 rounded-xl bg-sage-soft/75 px-4 py-3 text-xs text-primary">
            <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5" />
            <span>
              Meet in a public location during daylight hours. Inspect every item thoroughly before
              confirming the handoff.
            </span>
          </div>
        </Card>
      )}

      {/* Post-completion rating & review */}
      {trade.status === "completed" && partner && (
        <Card className="p-6 space-y-4 border-primary/25 bg-sage-soft/35">
          <div className="space-y-1">
            <h2 className="font-heading text-lg font-bold text-foreground">
              Rate your swap with {partner.display_name}
            </h2>
            <p className="text-xs text-muted-foreground">
              Reviews help build trust across the Swapers community.
            </p>
          </div>
          {reviewSubmitted ? (
            <p className="text-sm font-medium text-primary">
              Thanks! Your review has been published and added to {partner.display_name}&apos;s reputation score.
            </p>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center gap-1.5">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setReviewRating(n)}
                    aria-label={`${n} stars`}
                    className="cursor-pointer p-1"
                  >
                    <Star
                      className={`h-6 w-6 ${
                        n <= reviewRating ? "fill-accent text-accent" : "text-muted-foreground/40"
                      }`}
                    />
                  </button>
                ))}
              </div>
              <Input
                value={reviewComment}
                onChange={(e) => setReviewComment(e.target.value)}
                placeholder="Share a quick note on item condition and meetup punctuality..."
                maxLength={800}
                className="bg-card"
              />
              <Button
                size="sm"
                onClick={async () => {
                  if (!session?.access_token) return;
                  try {
                    await apiFetch("/reviews", {
                      method: "POST",
                      requireAuth: true,
                      accessToken: session.access_token,
                      body: JSON.stringify({
                        trade_id: trade.id,
                        reviewee_id: partner.id,
                        rating: reviewRating,
                        comment: reviewComment.trim(),
                      }),
                    });
                    setReviewSubmitted(true);
                  } catch (err) {
                    setError(err instanceof ApiError ? err.message : "Could not submit review.");
                  }
                }}
              >
                Submit review
              </Button>
            </div>
          )}
        </Card>
      )}

      {/* Negotiation / Offer History */}
      <Card className="p-6 space-y-4">
        <h2 className="font-heading text-lg font-bold text-foreground">
          Negotiation history ({trade.offers.length})
        </h2>
        <div className="space-y-3">
          {trade.offers.map((offer) => (
            <div
              key={offer.id}
              className="rounded-xl border border-border bg-background p-4 space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-foreground">
                    {offer.proposed_by?.display_name || "Member"}
                  </span>
                  <span className="text-muted-foreground">
                    · {formatRelativeDate(offer.created_at)}
                  </span>
                </div>
                <Badge
                  variant={
                    offer.status === "accepted"
                      ? "sage"
                      : offer.status === "open"
                      ? "accent"
                      : "outline"
                  }
                >
                  {offer.status}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Offered:{" "}
                <strong className="text-foreground">
                  {(offer.snapshot.offered || []).map((i) => i.title).join(", ")}
                </strong>{" "}
                ↔ Requested:{" "}
                <strong className="text-foreground">
                  {(offer.snapshot.requested || []).map((i) => i.title).join(", ")}
                </strong>
              </p>
              {offer.message && (
                <p className="text-sm text-foreground/90 rounded-lg bg-muted/60 px-3 py-2">
                  &ldquo;{offer.message}&rdquo;
                </p>
              )}
              {offer.snapshot.meetup_location && (
                <p className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <MapPin className="h-3.5 w-3.5" /> {offer.snapshot.meetup_location}
                </p>
              )}
            </div>
          ))}
        </div>
      </Card>

      {counterOpen && counterTargetListing && partner && (
        <ProposeSwapModal
          open={counterOpen}
          onClose={() => setCounterOpen(false)}
          targetListing={counterTargetListing}
          counterMode={{
            tradeId: trade.id,
            counterpartyId: partner.id,
            initialOfferedIds: myItems.map((i) => i.listing_id),
            initialRequestedIds: theirItems.map((i) => i.listing_id),
            onSuccess: (updated) => {
              setTrade(updated);
              setSuccess("Counter-offer sent! Waiting for your partner to respond.");
            },
          }}
        />
      )}
    </div>
  );
}
