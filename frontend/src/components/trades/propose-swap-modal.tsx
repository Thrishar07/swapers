"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowLeftRight, Check, Plus, X } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { formatApproxValue } from "@/lib/utils";
import type { Listing, Trade } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Input, Label, Textarea } from "@/components/ui/form-controls";
import { Skeleton } from "@/components/ui/surface";

interface ProposeSwapModalProps {
  open: boolean;
  onClose: () => void;
  targetListing: Listing;
  defaultOfferedId?: string;
  counterMode?: {
    tradeId: string;
    counterpartyId: string;
    initialOfferedIds: string[];
    initialRequestedIds: string[];
    onSuccess: (updated: Trade) => void;
  };
}

export function ProposeSwapModal({
  open,
  onClose,
  targetListing,
  defaultOfferedId,
  counterMode,
}: ProposeSwapModalProps) {
  const router = useRouter();
  const { user, session } = useAuth();

  const [myListings, setMyListings] = useState<Listing[]>([]);
  const [theirListings, setTheirListings] = useState<Listing[]>([targetListing]);
  const [offeredIds, setOfferedIds] = useState<string[]>(
    counterMode?.initialOfferedIds ?? (defaultOfferedId ? [defaultOfferedId] : [])
  );
  const [requestedIds, setRequestedIds] = useState<string[]>(
    counterMode?.initialRequestedIds ?? [targetListing.id]
  );
  const [message, setMessage] = useState("");
  const [meetupLocation, setMeetupLocation] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !user || !session?.access_token) return;
    let active = true;
    setLoading(true);
    setError(null);

    const otherOwnerId = counterMode?.counterpartyId || targetListing.owner_id;
    Promise.all([
      apiFetch<Listing[]>("/listings/me?status=available", {
        requireAuth: true,
        accessToken: session.access_token,
      }),
      apiFetch<Listing[]>(`/profiles/${otherOwnerId}/listings`, {
        accessToken: session.access_token,
      }),
    ])
      .then(([mine, theirs]) => {
        if (!active) return;
        setMyListings(mine);
        setTheirListings(theirs.length > 0 ? theirs : [targetListing]);
        if (!counterMode) {
          if (defaultOfferedId && mine.some((l) => l.id === defaultOfferedId)) {
            setOfferedIds([defaultOfferedId]);
          } else if (mine.length === 1) {
            setOfferedIds([mine[0].id]);
          }
          setRequestedIds([targetListing.id]);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load available items.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [open, user, session?.access_token, targetListing, defaultOfferedId, counterMode]);

  if (!open) return null;

  const toggleId = (list: string[], id: string, setter: (v: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (offeredIds.length === 0) {
      setError("Select at least one of your items to offer.");
      return;
    }
    if (requestedIds.length === 0) {
      setError("Select at least one item you'd like in return.");
      return;
    }

    setSubmitting(true);
    try {
      if (counterMode) {
        const updated = await apiFetch<Trade>(`/trades/${counterMode.tradeId}/counter`, {
          method: "POST",
          requireAuth: true,
          accessToken: session?.access_token,
          body: JSON.stringify({
            offered_listing_ids: offeredIds,
            requested_listing_ids: requestedIds,
            message: message.trim(),
            meetup_location: meetupLocation.trim() || null,
          }),
        });
        counterMode.onSuccess(updated);
        onClose();
      } else {
        const created = await apiFetch<Trade>("/trades", {
          method: "POST",
          requireAuth: true,
          accessToken: session?.access_token,
          body: JSON.stringify({
            offered_listing_ids: offeredIds,
            requested_listing_ids: requestedIds,
            message: message.trim(),
            meetup_location: meetupLocation.trim() || null,
          }),
        });
        onClose();
        router.push(`/dashboard/trades/${created.id}`);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit trade proposal.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-foreground/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={counterMode ? "Send counter-offer" : "Propose a swap"}
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-border bg-card shadow-2xl">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-border bg-card px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sage-soft text-primary">
              <ArrowLeftRight className="h-4.5 w-4.5" />
            </span>
            <div>
              <h2 className="font-heading text-lg font-bold text-foreground">
                {counterMode ? "Send counter-offer" : "Propose a barter swap"}
              </h2>
              <p className="text-xs text-muted-foreground">
                Nothing reserves until the other participant accepts.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="flex h-8 w-8 items-center justify-center rounded-lg hover:bg-muted cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6 p-6">
          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-3.5 py-2.5 text-sm text-destructive">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {loading ? (
            <div className="space-y-3">
              <Skeleton className="h-20 w-full rounded-xl" />
              <Skeleton className="h-20 w-full rounded-xl" />
            </div>
          ) : (
            <div className="grid gap-6 md:grid-cols-2">
              {/* Offer side */}
              <div className="space-y-2.5">
                <Label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  You offer ({offeredIds.length} selected)
                </Label>
                {myListings.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-input bg-muted/40 p-5 text-center space-y-2">
                    <p className="text-xs text-muted-foreground">
                      You need at least one available listing to propose a swap.
                    </p>
                    <Link href="/listings/new" onClick={onClose}>
                      <Button size="sm" variant="outline">
                        <Plus className="h-3.5 w-3.5" /> List an item
                      </Button>
                    </Link>
                  </div>
                ) : (
                  <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                    {myListings.map((item) => {
                      const selected = offeredIds.includes(item.id);
                      return (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => toggleId(offeredIds, item.id, setOfferedIds)}
                          className={`flex w-full items-center gap-3 rounded-xl border p-2.5 text-left transition-colors cursor-pointer ${
                            selected
                              ? "border-primary bg-sage-soft/55"
                              : "border-border bg-background hover:border-primary/40"
                          }`}
                        >
                          <span
                            className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                              selected
                                ? "border-primary bg-primary text-primary-foreground"
                                : "border-input bg-card"
                            }`}
                          >
                            {selected && <Check className="h-3.5 w-3.5" />}
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-medium text-foreground">{item.title}</p>
                            <p className="text-[11px] text-muted-foreground">
                              {formatApproxValue(item.approx_value, item.currency)} · {item.city}
                            </p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Request side */}
              <div className="space-y-2.5">
                <Label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  You request ({requestedIds.length} selected)
                </Label>
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {theirListings.map((item) => {
                    const selected = requestedIds.includes(item.id);
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => toggleId(requestedIds, item.id, setRequestedIds)}
                        className={`flex w-full items-center gap-3 rounded-xl border p-2.5 text-left transition-colors cursor-pointer ${
                          selected
                            ? "border-accent bg-accent-soft/60"
                            : "border-border bg-background hover:border-accent/40"
                        }`}
                      >
                        <span
                          className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                            selected
                              ? "border-accent bg-accent text-white"
                              : "border-input bg-card"
                          }`}
                        >
                          {selected && <Check className="h-3.5 w-3.5" />}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium text-foreground">{item.title}</p>
                          <p className="text-[11px] text-muted-foreground">
                            {formatApproxValue(item.approx_value, item.currency)} · {item.city}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="swap-message">Message to trade partner (optional)</Label>
              <Textarea
                id="swap-message"
                rows={2}
                maxLength={1000}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Share condition notes, flexibility, or a suggested time to meet."
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="swap-meetup">Suggested public meetup place (optional)</Label>
              <Input
                id="swap-meetup"
                maxLength={250}
                value={meetupLocation}
                onChange={(e) => setMeetupLocation(e.target.value)}
                placeholder="e.g., Third Wave Coffee, Indiranagar"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 border-t border-border pt-4">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={submitting || loading || myListings.length === 0}
              id="confirm-propose-swap-btn"
            >
              {submitting
                ? "Sending..."
                : counterMode
                ? "Send counter-offer"
                : "Send swap proposal"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
