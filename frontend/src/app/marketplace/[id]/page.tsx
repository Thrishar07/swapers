"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowLeftRight,
  Bookmark,
  Flag,
  MapPin,
  Package,
  Pencil,
  ShieldCheck,
  Star,
  Trash2,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { CATEGORY_LABELS, CONDITION_LABELS } from "@/lib/constants";
import { formatApproxValue, formatRelativeDate } from "@/lib/utils";
import type { Listing } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ProposeSwapModal } from "@/components/trades/propose-swap-modal";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function ListingDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, session } = useAuth();

  const [listing, setListing] = useState<Listing | null>(null);
  const [activePhoto, setActivePhoto] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [swapModalOpen, setSwapModalOpen] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiFetch<Listing>(`/listings/${params.id}`, { accessToken: session?.access_token })
      .then((data) => {
        if (!active) return;
        setListing(data);
        const primaryIdx = Math.max(
          0,
          data.images.findIndex((img) => img.is_primary)
        );
        setActivePhoto(primaryIdx);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Could not load this listing.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [params.id, session?.access_token]);

  const isOwner = Boolean(user && listing && user.id === listing.owner_id);

  const handleToggleSave = async () => {
    if (!listing) return;
    if (!user) {
      router.push(`/login?next=/marketplace/${listing.id}`);
      return;
    }
    try {
      await apiFetch(`/saved/${listing.id}`, {
        method: listing.is_saved ? "DELETE" : "POST",
        requireAuth: true,
        accessToken: session?.access_token,
      });
      setListing({ ...listing, is_saved: !listing.is_saved });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update bookmark.");
    }
  };

  const handleDelete = async () => {
    if (!listing || !window.confirm("Remove this listing from the marketplace?")) return;
    setDeleting(true);
    try {
      await apiFetch(`/listings/${listing.id}`, {
        method: "DELETE",
        requireAuth: true,
        accessToken: session?.access_token,
      });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove listing.");
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 grid gap-8 lg:grid-cols-12">
        <Skeleton className="lg:col-span-7 aspect-[4/3] rounded-3xl" />
        <div className="lg:col-span-5 space-y-4">
          <Skeleton className="h-8 w-3/4" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    );
  }

  if (error || !listing) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold text-foreground">Listing unavailable</h1>
        <p className="text-sm text-muted-foreground">{error || "We could not find this item."}</p>
        <Link href="/marketplace">
          <Button variant="outline">
            <ArrowLeft className="h-4 w-4" /> Back to marketplace
          </Button>
        </Link>
      </div>
    );
  }

  const currentImage = listing.images[activePhoto]?.public_url;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      <Link
        href="/marketplace"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to marketplace
      </Link>

      <div className="grid gap-10 lg:grid-cols-12 items-start">
        {/* Photo gallery */}
        <div className="lg:col-span-7 space-y-3">
          <div className="overflow-hidden rounded-3xl border border-border bg-muted aspect-[4/3]">
            {currentImage ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={currentImage}
                alt={listing.title}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-muted-foreground">
                <Package className="h-12 w-12 opacity-40" />
                <span className="text-sm">No photos provided</span>
              </div>
            )}
          </div>

          {listing.images.length > 1 && (
            <div className="grid grid-cols-5 gap-2.5">
              {listing.images.map((img, idx) => (
                <button
                  key={img.id}
                  type="button"
                  onClick={() => setActivePhoto(idx)}
                  className={`overflow-hidden rounded-xl border aspect-[4/3] bg-muted cursor-pointer transition-all ${
                    idx === activePhoto
                      ? "border-primary ring-2 ring-primary/20"
                      : "border-border opacity-75 hover:opacity-100"
                  }`}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={img.public_url} alt="" className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}

          {/* Description */}
          <Card className="p-6 space-y-3 mt-6">
            <h2 className="font-heading text-lg font-semibold text-foreground">
              Item details &amp; condition
            </h2>
            <p className="text-sm text-foreground/85 whitespace-pre-line leading-relaxed">
              {listing.description}
            </p>
            {listing.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-2">
                {listing.tags.map((tag) => (
                  <Badge key={tag} variant="outline">
                    #{tag}
                  </Badge>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Right Info Sidebar */}
        <div className="lg:col-span-5 space-y-5 lg:sticky lg:top-24">
          <Card className="p-6 space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="sage">{CATEGORY_LABELS[listing.category]}</Badge>
              <Badge>{CONDITION_LABELS[listing.condition]}</Badge>
              {listing.status !== "available" && (
                <Badge variant="accent">{listing.status}</Badge>
              )}
            </div>

            <div className="space-y-2">
              <h1 className="font-heading text-2xl sm:text-3xl font-bold text-foreground leading-tight">
                {listing.title}
              </h1>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5" />
                  {listing.city} (within {listing.search_radius_km} km)
                </span>
                <span>Posted {formatRelativeDate(listing.created_at)}</span>
              </div>
            </div>

            <div className="rounded-xl bg-muted/70 px-4 py-3 flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                Indicative approx. value
              </span>
              <span className="font-heading text-base font-bold text-foreground">
                {formatApproxValue(listing.approx_value, listing.currency)}
              </span>
            </div>

            {/* Wanted preferences */}
            <div className="space-y-2.5 border-t border-border pt-4">
              <h2 className="flex items-center gap-1.5 font-heading text-sm font-bold text-foreground">
                <ArrowLeftRight className="h-4 w-4 text-accent" />
                Looking for in exchange
              </h2>
              {listing.wanted_preferences.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  Open to interesting barter offers across categories.
                </p>
              ) : (
                <ul className="space-y-2">
                  {listing.wanted_preferences.map((want) => (
                    <li
                      key={want.id || want.desired_title}
                      className="rounded-xl border border-border bg-background px-3.5 py-2.5 text-sm"
                    >
                      <p className="font-medium text-foreground">{want.desired_title}</p>
                      {(want.desired_category || want.min_condition || want.desired_description) && (
                        <p className="text-xs text-muted-foreground mt-0.5">
                          {[
                            want.desired_category ? CATEGORY_LABELS[want.desired_category] : null,
                            want.min_condition ? `${CONDITION_LABELS[want.min_condition]}+` : null,
                            want.desired_description || null,
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Actions */}
            <div className="space-y-2.5 pt-2">
              {isOwner ? (
                <div className="grid grid-cols-2 gap-2.5">
                  <Link href={`/listings/${listing.id}/edit`}>
                    <Button variant="outline" className="w-full">
                      <Pencil className="h-4 w-4" /> Edit
                    </Button>
                  </Link>
                  <Button
                    variant="destructive"
                    onClick={handleDelete}
                    disabled={deleting || listing.status === "reserved"}
                  >
                    <Trash2 className="h-4 w-4" /> {deleting ? "Removing..." : "Remove"}
                  </Button>
                </div>
              ) : (
                <>
                  <Button
                    className="w-full"
                    size="lg"
                    disabled={listing.status !== "available"}
                    onClick={() => {
                      if (!user) {
                        router.push(`/login?next=/marketplace/${listing.id}`);
                        return;
                      }
                      setSwapModalOpen(true);
                    }}
                    id="propose-swap-btn"
                  >
                    <ArrowLeftRight className="h-4 w-4" />
                    {listing.status === "available" ? "Propose a swap" : `Item ${listing.status}`}
                  </Button>
                  <Button variant="outline" className="w-full" onClick={handleToggleSave}>
                    <Bookmark
                      className={`h-4 w-4 ${listing.is_saved ? "fill-primary text-primary" : ""}`}
                    />
                    {listing.is_saved ? "Saved to bookmarks" : "Save item"}
                  </Button>
                  <button
                    type="button"
                    onClick={async () => {
                      if (!user || !session?.access_token) {
                        router.push(`/login?next=/marketplace/${listing.id}`);
                        return;
                      }
                      const reason = window.prompt("Why are you reporting this listing?");
                      if (!reason || reason.trim().length < 3) return;
                      try {
                        await apiFetch("/reports", {
                          method: "POST",
                          requireAuth: true,
                          accessToken: session.access_token,
                          body: JSON.stringify({
                            target_type: "listing",
                            target_id: listing.id,
                            reason: reason.trim(),
                          }),
                        });
                        window.alert("Report submitted for moderation review.");
                      } catch (err) {
                        setError(err instanceof ApiError ? err.message : "Could not submit report.");
                      }
                    }}
                    className="inline-flex w-full items-center justify-center gap-1.5 py-1.5 text-xs font-medium text-muted-foreground hover:text-destructive transition-colors cursor-pointer"
                  >
                    <Flag className="h-3.5 w-3.5" /> Report suspicious listing
                  </button>
                </>
              )}
            </div>
          </Card>

          {/* Owner Card */}
          {listing.owner && (
            <Link href={`/users/${listing.owner.id}`} className="block">
              <Card className="p-5 flex items-center justify-between gap-4 hover:border-primary/40 transition-colors">
                <div className="flex items-center gap-3 min-w-0">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-sage-soft font-heading text-sm font-bold text-primary">
                    {listing.owner.display_name.slice(0, 1).toUpperCase()}
                  </span>
                  <div className="min-w-0">
                    <p className="font-heading text-sm font-bold text-foreground truncate">
                      {listing.owner.display_name}
                    </p>
                    <p className="text-xs text-muted-foreground truncate">
                      {listing.owner.city || "Community member"} ·{" "}
                      {listing.owner.completed_trades_count} swaps
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1 rounded-full bg-muted px-2.5 py-1 text-xs font-semibold text-foreground">
                  <Star className="h-3.5 w-3.5 fill-accent text-accent" />
                  {Number(listing.owner.reputation_score) > 0
                    ? Number(listing.owner.reputation_score).toFixed(1)
                    : "New"}
                </div>
              </Card>
            </Link>
          )}

          {/* Safety reminder */}
          <div className="flex items-start gap-2.5 rounded-2xl bg-sage-soft/75 px-4 py-3.5 text-xs text-primary leading-relaxed">
            <ShieldCheck className="h-4.5 w-4.5 shrink-0 mt-0.5" />
            <span>
              <strong>Safe swapping:</strong> Always meet in a well-lit public place and inspect
              both items carefully before confirming your exchange.
            </span>
          </div>
        </div>
      </div>

      {swapModalOpen && (
        <ProposeSwapModal
          open={swapModalOpen}
          onClose={() => setSwapModalOpen(false)}
          targetListing={listing}
        />
      )}
    </div>
  );
}
