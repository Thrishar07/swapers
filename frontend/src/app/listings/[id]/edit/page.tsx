"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { Listing } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ListingForm } from "@/components/marketplace/listing-form";
import { Skeleton } from "@/components/ui/surface";

export default function EditListingPage() {
  const params = useParams<{ id: string }>();
  const { user, session } = useAuth();
  const [listing, setListing] = useState<Listing | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiFetch<Listing>(`/listings/${params.id}`, { accessToken: session?.access_token })
      .then((data) => {
        if (!active) return;
        if (user && data.owner_id !== user.id) {
          setError("You can only edit your own listings.");
        } else {
          setListing(data);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Could not load listing.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [params.id, session?.access_token, user]);

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href={`/marketplace/${params.id}`}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
      >
        <ArrowLeft className="h-4 w-4" /> Back to listing
      </Link>

      <div className="space-y-1.5">
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
          Edit listing
        </h1>
        <p className="text-sm text-muted-foreground">
          Update item details, availability, or what you want in return.
        </p>
      </div>

      {loading ? (
        <Skeleton className="h-80 w-full rounded-2xl" />
      ) : error || !listing ? (
        <div className="rounded-2xl border border-destructive/25 bg-destructive-soft p-6 text-sm text-destructive">
          {error || "Listing not found."}
        </div>
      ) : (
        <ListingForm mode="edit" initialListing={listing} />
      )}
    </div>
  );
}
