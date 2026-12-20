"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { ListingForm } from "@/components/marketplace/listing-form";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/surface";

export default function NewListingPage() {
  const { user, loading } = useAuth();

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/marketplace"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
      >
        <ArrowLeft className="h-4 w-4" /> Back to marketplace
      </Link>

      <div className="space-y-1.5">
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
          List an item to swap
        </h1>
        <p className="text-sm text-muted-foreground">
          Share clear photos, honest condition notes, and what you&apos;d love in return.
        </p>
      </div>

      {!loading && !user ? (
        <Card className="p-8 text-center space-y-4">
          <h2 className="font-heading text-xl font-bold text-foreground">Sign in required</h2>
          <p className="text-sm text-muted-foreground">
            Create an account or sign in to publish listings and upload photos.
          </p>
          <div className="flex items-center justify-center gap-3">
            <Link href="/login?next=/listings/new">
              <Button>Sign in</Button>
            </Link>
            <Link href="/register">
              <Button variant="outline">Create account</Button>
            </Link>
          </div>
        </Card>
      ) : (
        <ListingForm mode="create" />
      )}
    </div>
  );
}
