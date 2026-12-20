"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Plus, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { CATEGORIES, CONDITIONS } from "@/lib/constants";
import type { Listing, PaginatedResponse } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { ItemCard } from "@/components/marketplace/item-card";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form-controls";
import { Skeleton } from "@/components/ui/surface";

const PAGE_SIZE = 12;

export default function MarketplacePage() {
  const router = useRouter();
  const { user, session } = useAuth();

  const [q, setQ] = useState("");
  const [appliedQ, setAppliedQ] = useState("");
  const [category, setCategory] = useState("");
  const [condition, setCondition] = useState("");
  const [city, setCity] = useState("");
  const [maxValue, setMaxValue] = useState("");
  const [sort, setSort] = useState("newest");
  const [offset, setOffset] = useState(0);
  const [showFilters, setShowFilters] = useState(false);

  const [listings, setListings] = useState<Listing[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchListings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (appliedQ) params.set("q", appliedQ);
      if (category) params.set("category", category);
      if (condition) params.set("condition", condition);
      if (city.trim()) params.set("city", city.trim());
      if (maxValue.trim() && !Number.isNaN(Number(maxValue))) params.set("max_value", maxValue.trim());
      params.set("sort", sort);
      params.set("limit", String(PAGE_SIZE));
      params.set("offset", String(offset));

      const data = await apiFetch<PaginatedResponse<Listing>>(
        `/listings?${params.toString()}`,
        { accessToken: session?.access_token }
      );
      setListings(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to reach the Swapers API. Start the FastAPI backend at localhost:8000 to browse live listings."
      );
      setListings([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [appliedQ, category, condition, city, maxValue, sort, offset, session?.access_token]);

  useEffect(() => {
    fetchListings();
  }, [fetchListings]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    setAppliedQ(q.trim());
  };

  const handleReset = () => {
    setQ("");
    setAppliedQ("");
    setCategory("");
    setCondition("");
    setCity("");
    setMaxValue("");
    setSort("newest");
    setOffset(0);
  };

  const handleToggleSave = async (listingId: string, currentlySaved: boolean) => {
    if (!user) {
      router.push("/login?next=/marketplace");
      return;
    }
    try {
      await apiFetch(`/saved/${listingId}`, {
        method: currentlySaved ? "DELETE" : "POST",
        requireAuth: true,
        accessToken: session?.access_token,
      });
      setListings((prev) =>
        prev.map((item) =>
          item.id === listingId ? { ...item, is_saved: !currentlySaved } : item
        )
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update bookmark.");
    }
  };

  const hasActiveFilters = Boolean(appliedQ || category || condition || city || maxValue);
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1.5">
          <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
            Marketplace
          </h1>
          <p className="text-sm text-muted-foreground">
            Browse items available for cash-free barter across your community.
          </p>
        </div>
        <Link href="/listings/new">
          <Button id="marketplace-new-listing-btn">
            <Plus className="h-4 w-4" />
            List an item
          </Button>
        </Link>
      </div>

      {/* Search & Filter Bar */}
      <div className="rounded-2xl border border-border bg-card p-4 space-y-4">
        <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              id="marketplace-search-input"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search keyboards, cameras, bicycles, books..."
              className="pl-10"
            />
          </div>
          <div className="flex items-center gap-2">
            <Button type="submit" id="marketplace-search-btn">
              Search
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => setShowFilters((v) => !v)}
              className="shrink-0"
            >
              <SlidersHorizontal className="h-4 w-4" />
              Filters
            </Button>
          </div>
        </form>

        {/* Quick category pills */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <button
            type="button"
            onClick={() => {
              setCategory("");
              setOffset(0);
            }}
            className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              category === ""
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-foreground hover:bg-[#e5e2d8]"
            }`}
          >
            All items
          </button>
          {CATEGORIES.map((cat) => (
            <button
              key={cat.value}
              type="button"
              onClick={() => {
                setCategory(cat.value);
                setOffset(0);
              }}
              className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                category === cat.value
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted text-foreground hover:bg-[#e5e2d8]"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        {/* Advanced filter row */}
        {showFilters && (
          <div className="grid gap-3 border-t border-border pt-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <label htmlFor="filter-condition" className="text-xs font-medium text-muted-foreground">
                Condition
              </label>
              <Select
                id="filter-condition"
                value={condition}
                onChange={(e) => {
                  setCondition(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="">Any condition</option>
                {CONDITIONS.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <label htmlFor="filter-city" className="text-xs font-medium text-muted-foreground">
                City / area
              </label>
              <Input
                id="filter-city"
                value={city}
                onChange={(e) => {
                  setCity(e.target.value);
                  setOffset(0);
                }}
                placeholder="e.g., Bengaluru"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="filter-max-value" className="text-xs font-medium text-muted-foreground">
                Max approx. value (₹)
              </label>
              <Input
                id="filter-max-value"
                type="number"
                min="0"
                step="500"
                value={maxValue}
                onChange={(e) => {
                  setMaxValue(e.target.value);
                  setOffset(0);
                }}
                placeholder="e.g., 20000"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="filter-sort" className="text-xs font-medium text-muted-foreground">
                Sort by
              </label>
              <Select
                id="filter-sort"
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="newest">Newest first</option>
                <option value="value_asc">Approx. value: Low to High</option>
                <option value="value_desc">Approx. value: High to Low</option>
              </Select>
            </div>
          </div>
        )}
      </div>

      {/* Results meta */}
      <div className="flex items-center justify-between gap-4 text-sm text-muted-foreground">
        <span>
          {loading ? "Loading listings..." : `${total} item${total === 1 ? "" : "s"} available`}
        </span>
        {hasActiveFilters && (
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset filters
          </button>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-accent/30 bg-accent-soft px-4 py-3 text-sm text-accent-foreground"
        >
          <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Grid */}
      {loading ? (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="space-y-3 rounded-2xl border border-border bg-card p-3">
              <Skeleton className="aspect-[4/3] w-full" />
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-3.5 w-1/2" />
            </div>
          ))}
        </div>
      ) : listings.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-input bg-card px-6 py-16 text-center space-y-4">
          <h2 className="font-heading text-xl font-bold text-foreground">No items match yet</h2>
          <p className="mx-auto max-w-md text-sm text-muted-foreground">
            Try clearing a filter, or be the first to list something in this category.
          </p>
          <div className="flex items-center justify-center gap-3">
            {hasActiveFilters && (
              <Button variant="outline" onClick={handleReset}>
                Clear filters
              </Button>
            )}
            <Link href="/listings/new">
              <Button>List an item</Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {listings.map((item) => (
            <ItemCard
              key={item.id}
              listing={item}
              onToggleSave={handleToggleSave}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-4">
          <Button
            variant="outline"
            size="sm"
            disabled={offset === 0}
            onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
          >
            Previous
          </Button>
          <span className="text-xs font-medium text-muted-foreground">
            Page {currentPage} of {totalPages}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={offset + PAGE_SIZE >= total}
            onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
