"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeftRight, Bookmark, MapPin, Package } from "lucide-react";
import type { Listing } from "@/types";
import { CATEGORY_LABELS, CONDITION_LABELS } from "@/lib/constants";
import { cn, formatApproxValue } from "@/lib/utils";
import { Badge } from "@/components/ui/surface";

interface ItemCardProps {
  listing: Listing;
  onToggleSave?: (listingId: string, currentlySaved: boolean) => Promise<void> | void;
  showSave?: boolean;
}

export function ItemCard({ listing, onToggleSave, showSave = true }: ItemCardProps) {
  const [saving, setSaving] = useState(false);
  const primaryImage =
    listing.images.find((img) => img.is_primary)?.public_url || listing.images[0]?.public_url;
  const firstWant = listing.wanted_preferences[0];

  const handleSaveClick = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!onToggleSave || saving) return;
    setSaving(true);
    try {
      await onToggleSave(listing.id, listing.is_saved);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Link
      href={`/marketplace/${listing.id}`}
      className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-card transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/35 hover:shadow-[0_10px_28px_rgba(20,83,69,0.08)]"
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-muted">
        {primaryImage ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={primaryImage}
            alt={listing.title}
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-muted-foreground">
            <Package className="h-8 w-8 opacity-45" />
            <span className="text-xs font-medium">{CATEGORY_LABELS[listing.category]}</span>
          </div>
        )}

        <div className="absolute left-3 top-3 flex items-center gap-1.5">
          <Badge className="bg-card/92 text-foreground backdrop-blur-sm shadow-xs">
            {CONDITION_LABELS[listing.condition] || listing.condition}
          </Badge>
        </div>

        {showSave && onToggleSave && (
          <button
            type="button"
            onClick={handleSaveClick}
            disabled={saving}
            aria-label={listing.is_saved ? "Remove bookmark" : "Save item"}
            className={cn(
              "absolute right-3 top-3 flex h-8.5 w-8.5 items-center justify-center rounded-full backdrop-blur-sm transition-colors cursor-pointer",
              listing.is_saved
                ? "bg-primary text-primary-foreground shadow-sm"
                : "bg-card/90 text-foreground hover:bg-card"
            )}
          >
            <Bookmark className={cn("h-4 w-4", listing.is_saved && "fill-current")} />
          </button>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-start justify-between gap-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            {CATEGORY_LABELS[listing.category] || listing.category}
          </p>
          <span className="text-xs font-medium text-muted-foreground whitespace-nowrap">
            {formatApproxValue(listing.approx_value, listing.currency)}
          </span>
        </div>

        <h3 className="mt-1.5 font-heading text-base font-semibold text-foreground line-clamp-1 group-hover:text-primary transition-colors">
          {listing.title}
        </h3>

        {firstWant && (
          <div className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-muted/75 px-2.5 py-1.5 text-xs text-foreground/85">
            <ArrowLeftRight className="h-3.5 w-3.5 shrink-0 text-accent" />
            <span className="truncate">
              Wants: <strong className="font-medium">{firstWant.desired_title}</strong>
              {listing.wanted_preferences.length > 1
                ? ` +${listing.wanted_preferences.length - 1}`
                : ""}
            </span>
          </div>
        )}

        <div className="mt-auto flex items-center justify-between gap-2 border-t border-border/70 pt-3 mt-4 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 truncate">
            <MapPin className="h-3.5 w-3.5 shrink-0" />
            {listing.city}
          </span>
          <span className="truncate font-medium text-foreground/75">
            {listing.owner?.display_name || "Community member"}
          </span>
        </div>
      </div>
    </Link>
  );
}
