"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ImagePlus, Plus, Sparkles, Trash2, UploadCloud, X } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { apiFetch, ApiError } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { CATEGORIES, CONDITIONS, type CategoryValue, type ConditionValue } from "@/lib/constants";
import type { AIListingDraft, AIValuation, Listing, WantedPreference } from "@/types";
import { Button } from "@/components/ui/button";
import { Input, Label, Select, Textarea } from "@/components/ui/form-controls";
import { Badge, Card } from "@/components/ui/surface";

interface UploadedPhoto {
  storage_path: string;
  public_url: string;
  is_primary: boolean;
}

interface ListingFormProps {
  mode: "create" | "edit";
  initialListing?: Listing;
}

export function ListingForm({ mode, initialListing }: ListingFormProps) {
  const router = useRouter();
  const { user, session, profile } = useAuth();

  const [title, setTitle] = useState(initialListing?.title ?? "");
  const [description, setDescription] = useState(initialListing?.description ?? "");
  const [category, setCategory] = useState<CategoryValue>(initialListing?.category ?? "electronics");
  const [condition, setCondition] = useState<ConditionValue>(initialListing?.condition ?? "good");
  const [approxValue, setApproxValue] = useState(
    initialListing?.approx_value !== null && initialListing?.approx_value !== undefined
      ? String(initialListing.approx_value)
      : ""
  );
  const [city, setCity] = useState(initialListing?.city ?? profile?.city ?? "");
  const [radiusKm, setRadiusKm] = useState(String(initialListing?.search_radius_km ?? 25));
  const [tagsInput, setTagsInput] = useState((initialListing?.tags ?? []).join(", "));
  const [status, setStatus] = useState<"available" | "archived">(
    initialListing?.status === "archived" ? "archived" : "available"
  );

  const [wants, setWants] = useState<WantedPreference[]>(
    initialListing?.wanted_preferences?.length
      ? initialListing.wanted_preferences.map((w) => ({
          desired_title: w.desired_title,
          desired_category: w.desired_category ?? null,
          desired_description: w.desired_description ?? "",
          min_condition: w.min_condition ?? null,
        }))
      : [{ desired_title: "", desired_category: null, desired_description: "", min_condition: null }]
  );

  const [photos, setPhotos] = useState<UploadedPhoto[]>(
    initialListing?.images?.map((img) => ({
      storage_path: img.storage_path,
      public_url: img.public_url,
      is_primary: img.is_primary,
    })) ?? []
  );

  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [roughNote, setRoughNote] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [aiNote, setAiNote] = useState<string | null>(null);
  const [valuation, setValuation] = useState<AIValuation | null>(initialListing?.ai_valuation ?? null);

  const handleAiDraft = async () => {
    if (roughNote.trim().length < 5) {
      setError("Write a short description (at least 5 characters) for the AI assistant.");
      return;
    }
    setAiBusy(true);
    setError(null);
    setAiNote(null);
    try {
      const draft = await apiFetch<AIListingDraft>("/ai/draft-listing", {
        method: "POST",
        requireAuth: true,
        accessToken: session?.access_token,
        body: JSON.stringify({ rough_text: roughNote.trim() }),
      });
      setTitle(draft.title);
      setCategory(draft.category);
      setCondition(draft.condition_hint);
      setDescription(draft.description);
      setTagsInput(draft.tags.join(", "));
      if (draft.suggested_wants.length > 0) {
        setWants(
          draft.suggested_wants.slice(0, 3).map((w) => ({
            desired_title: w,
            desired_category: null,
            desired_description: "",
            min_condition: null,
          }))
        );
      }
      setAiNote(draft.note || `Draft generated via ${draft.provider}. Review before publishing.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "AI draft failed.");
    } finally {
      setAiBusy(false);
    }
  };

  const handleAiEstimateValue = async () => {
    if (title.trim().length < 3) {
      setError("Enter an item name first so AI can suggest an indicative range.");
      return;
    }
    setAiBusy(true);
    setError(null);
    try {
      const est = await apiFetch<AIValuation>("/ai/estimate-value", {
        method: "POST",
        requireAuth: true,
        accessToken: session?.access_token,
        body: JSON.stringify({
          title: title.trim(),
          category,
          condition,
          description: description.trim(),
          currency: "INR",
          listing_id: initialListing?.id ?? null,
        }),
      });
      setValuation(est);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not estimate indicative value.");
    } finally {
      setAiBusy(false);
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    if (!files.length) return;
    setError(null);

    if (photos.length + files.length > 8) {
      setError("You can upload up to 8 photographs per listing.");
      return;
    }

    const supabase = createClient();
    if (!supabase || !user) {
      setError("Connect Supabase Storage and sign in to upload photos.");
      return;
    }

    setUploading(true);
    try {
      const uploaded: UploadedPhoto[] = [];
      for (const file of files) {
        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
          throw new Error("Only JPEG, PNG, and WebP images are supported.");
        }
        if (file.size > 5 * 1024 * 1024) {
          throw new Error(`"${file.name}" exceeds the 5 MB image size limit.`);
        }
        const ext = file.name.split(".").pop()?.toLowerCase() || "jpg";
        const path = `${user.id}/${Date.now()}-${Math.random().toString(36).slice(2, 8)}.${ext}`;
        const { error: uploadError } = await supabase.storage
          .from("listing-images")
          .upload(path, file, { cacheControl: "3600", upsert: false });
        if (uploadError) {
          throw new Error(uploadError.message);
        }
        const { data: pub } = supabase.storage.from("listing-images").getPublicUrl(path);
        uploaded.push({
          storage_path: path,
          public_url: pub.publicUrl,
          is_primary: photos.length === 0 && uploaded.length === 0,
        });
      }
      setPhotos((prev) => [...prev, ...uploaded]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload photo.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const removePhoto = (index: number) => {
    setPhotos((prev) => {
      const next = prev.filter((_, i) => i !== index);
      if (next.length > 0 && !next.some((p) => p.is_primary)) {
        next[0] = { ...next[0], is_primary: true };
      }
      return next;
    });
  };

  const setPrimaryPhoto = (index: number) => {
    setPhotos((prev) => prev.map((p, i) => ({ ...p, is_primary: i === index })));
  };

  const addWantRow = () => {
    if (wants.length >= 10) return;
    setWants((prev) => [
      ...prev,
      { desired_title: "", desired_category: null, desired_description: "", min_condition: null },
    ]);
  };

  const updateWant = (index: number, patch: Partial<WantedPreference>) => {
    setWants((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  };

  const removeWant = (index: number) => {
    setWants((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const cleanedWants = wants
      .filter((w) => w.desired_title.trim().length >= 2)
      .map((w) => ({
        desired_title: w.desired_title.trim(),
        desired_category: w.desired_category || null,
        desired_description: (w.desired_description || "").trim(),
        min_condition: w.min_condition || null,
      }));

    const parsedValue = approxValue.trim() ? Number(approxValue) : null;
    if (parsedValue !== null && (Number.isNaN(parsedValue) || parsedValue < 0)) {
      setError("Approximate value must be a valid non-negative number.");
      return;
    }

    const tags = tagsInput
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean)
      .slice(0, 12);

    setSubmitting(true);
    try {
      if (mode === "create") {
        const created = await apiFetch<Listing>("/listings", {
          method: "POST",
          requireAuth: true,
          accessToken: session?.access_token,
          body: JSON.stringify({
            title: title.trim(),
            description: description.trim(),
            category,
            condition,
            approx_value: parsedValue,
            currency: "INR",
            city: city.trim(),
            search_radius_km: Number(radiusKm) || 25,
            tags,
            wanted_preferences: cleanedWants,
            images: photos.map((p, idx) => ({
              storage_path: p.storage_path,
              public_url: p.public_url,
              sort_order: idx,
              is_primary: p.is_primary,
            })),
          }),
        });
        router.push(`/marketplace/${created.id}`);
      } else if (initialListing) {
        await apiFetch<Listing>(`/listings/${initialListing.id}`, {
          method: "PATCH",
          requireAuth: true,
          accessToken: session?.access_token,
          body: JSON.stringify({
            title: title.trim(),
            description: description.trim(),
            category,
            condition,
            status,
            approx_value: parsedValue,
            city: city.trim(),
            search_radius_km: Number(radiusKm) || 25,
            tags,
          }),
        });
        await apiFetch<Listing>(`/listings/${initialListing.id}/wanted`, {
          method: "PUT",
          requireAuth: true,
          accessToken: session?.access_token,
          body: JSON.stringify(cleanedWants),
        });
        router.push(`/marketplace/${initialListing.id}`);
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not save listing. Make sure the FastAPI backend is running."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-8">
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive"
        >
          <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* AI Listing Assistant */}
      <Card className="p-5 border-primary/25 bg-sage-soft/45 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4.5 w-4.5 text-primary" />
            <h2 className="font-heading text-sm font-bold text-foreground">AI Listing Assistant</h2>
          </div>
          <Badge variant="sage">Optional · Review before saving</Badge>
        </div>
        <div className="flex flex-col sm:flex-row gap-2.5">
          <Input
            value={roughNote}
            onChange={(e) => setRoughNote(e.target.value)}
            placeholder="e.g., barely used casio guitar amp works great"
            className="bg-card"
          />
          <Button type="button" variant="default" size="sm" onClick={handleAiDraft} disabled={aiBusy}>
            <Sparkles className="h-3.5 w-3.5" />
            {aiBusy ? "Drafting..." : "Draft listing"}
          </Button>
          <Button type="button" variant="outline" size="sm" onClick={handleAiEstimateValue} disabled={aiBusy} className="bg-card">
            Estimate value
          </Button>
        </div>
        {aiNote && <p className="text-xs text-primary">{aiNote}</p>}
        {valuation && (
          <div className="rounded-xl border border-border bg-card p-3 space-y-1 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong className="text-foreground">
                Indicative range: ₹{valuation.min_value?.toLocaleString("en-IN")} – ₹{valuation.max_value?.toLocaleString("en-IN")}
              </strong>
              <Badge variant="outline">Confidence: {valuation.confidence}</Badge>
            </div>
            <p className="text-muted-foreground">{valuation.reasoning}</p>
            <p className="text-[11px] text-accent-foreground">{valuation.disclaimer}</p>
          </div>
        )}
      </Card>

      {/* Photos */}
      <Card className="p-6 space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="font-heading text-lg font-semibold text-foreground">Item photographs</h2>
            <p className="text-xs text-muted-foreground">
              Add clear daylight photos (up to 8, max 5 MB each · JPEG, PNG, or WebP).
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-input bg-background px-3.5 py-2 text-xs font-medium text-foreground hover:bg-muted transition-colors">
            <ImagePlus className="h-4 w-4 text-primary" />
            {uploading ? "Uploading..." : "Add photos"}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              disabled={uploading || mode === "edit"}
              onChange={handlePhotoUpload}
              className="hidden"
            />
          </label>
        </div>

        {photos.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-input bg-muted/40 py-10 text-center">
            <UploadCloud className="h-8 w-8 text-muted-foreground/60 mb-2" />
            <p className="text-sm font-medium text-foreground">No photos added yet</p>
            <p className="text-xs text-muted-foreground mt-1">
              Uploads go directly to Supabase Storage under your account folder.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {photos.map((photo, idx) => (
              <div
                key={photo.storage_path}
                className="relative group overflow-hidden rounded-xl border border-border aspect-[4/3] bg-muted"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={photo.public_url} alt={`Photo ${idx + 1}`} className="h-full w-full object-cover" />
                {mode === "create" && (
                  <button
                    type="button"
                    onClick={() => removePhoto(idx)}
                    aria-label="Remove photo"
                    className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-card/90 text-foreground hover:bg-destructive hover:text-white transition-colors cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setPrimaryPhoto(idx)}
                  className={`absolute bottom-2 left-2 rounded-full px-2 py-0.5 text-[11px] font-medium cursor-pointer ${
                    photo.is_primary
                      ? "bg-primary text-primary-foreground"
                      : "bg-card/90 text-foreground hover:bg-card"
                  }`}
                >
                  {photo.is_primary ? "Cover" : "Set cover"}
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Core Item Details */}
      <Card className="p-6 space-y-5">
        <h2 className="font-heading text-lg font-semibold text-foreground">About your item</h2>

        <div className="space-y-1.5">
          <Label htmlFor="listing-title">Item name</Label>
          <Input
            id="listing-title"
            required
            minLength={3}
            maxLength={120}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Keychron K2 Mechanical Keyboard"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="listing-category">Category</Label>
            <Select
              id="listing-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as CategoryValue)}
            >
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="listing-condition">Condition</Label>
            <Select
              id="listing-condition"
              value={condition}
              onChange={(e) => setCondition(e.target.value as ConditionValue)}
            >
              {CONDITIONS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label} — {c.description}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="listing-description">Description &amp; condition disclosure</Label>
          <Textarea
            id="listing-description"
            required
            minLength={10}
            maxLength={3000}
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe included accessories, age, and any scratches or wear so trade partners know exactly what to expect."
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1.5">
            <Label htmlFor="listing-value">Approx. value (optional, ₹)</Label>
            <Input
              id="listing-value"
              type="number"
              min="0"
              step="100"
              value={approxValue}
              onChange={(e) => setApproxValue(e.target.value)}
              placeholder="e.g., 6500"
            />
            <p className="text-[11px] text-muted-foreground">
              Indicative only—Swapers never uses money checkout.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="listing-city">Exchange city / area</Label>
            <Input
              id="listing-city"
              required
              minLength={2}
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="e.g., Bengaluru"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="listing-radius">Preferred radius (km)</Label>
            <Input
              id="listing-radius"
              type="number"
              min="1"
              max="500"
              value={radiusKm}
              onChange={(e) => setRadiusKm(e.target.value)}
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="listing-tags">Tags (comma-separated)</Label>
            <Input
              id="listing-tags"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="mechanical, wireless, desk setup"
            />
          </div>

          {mode === "edit" && (
            <div className="space-y-1.5">
              <Label htmlFor="listing-status">Listing availability</Label>
              <Select
                id="listing-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as "available" | "archived")}
              >
                <option value="available">Available for barter</option>
                <option value="archived">Unavailable / paused</option>
              </Select>
            </div>
          )}
        </div>
      </Card>

      {/* Wanted Preferences */}
      <Card className="p-6 space-y-5">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="font-heading text-lg font-semibold text-foreground">
              What are you looking for in return?
            </h2>
            <p className="text-xs text-muted-foreground">
              Our matching engine uses these preferences to find direct swaps and multi-person cycles.
            </p>
          </div>
          <Button type="button" variant="outline" size="sm" onClick={addWantRow} disabled={wants.length >= 10}>
            <Plus className="h-4 w-4" />
            Add preference
          </Button>
        </div>

        <div className="space-y-4">
          {wants.map((want, index) => (
            <div
              key={index}
              className="rounded-xl border border-border bg-muted/35 p-4 space-y-3"
            >
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="sm:col-span-2 space-y-1">
                  <Label htmlFor={`want-title-${index}`}>Desired item</Label>
                  <Input
                    id={`want-title-${index}`}
                    value={want.desired_title}
                    onChange={(e) => updateWant(index, { desired_title: e.target.value })}
                    placeholder="e.g., Wireless noise-cancelling headphones"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`want-cat-${index}`}>Category (optional)</Label>
                  <Select
                    id={`want-cat-${index}`}
                    value={want.desired_category ?? ""}
                    onChange={(e) =>
                      updateWant(index, {
                        desired_category: (e.target.value || null) as CategoryValue | null,
                      })
                    }
                  >
                    <option value="">Any category</option>
                    {CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
                <div className="flex-1 space-y-1">
                  <Label htmlFor={`want-desc-${index}`}>Notes (optional)</Label>
                  <Input
                    id={`want-desc-${index}`}
                    value={want.desired_description ?? ""}
                    onChange={(e) => updateWant(index, { desired_description: e.target.value })}
                    placeholder="Brand preferences, specs, or flexibility"
                  />
                </div>
                <div className="w-full sm:w-44 space-y-1">
                  <Label htmlFor={`want-cond-${index}`}>Minimum condition</Label>
                  <Select
                    id={`want-cond-${index}`}
                    value={want.min_condition ?? ""}
                    onChange={(e) =>
                      updateWant(index, {
                        min_condition: (e.target.value || null) as ConditionValue | null,
                      })
                    }
                  >
                    <option value="">Any condition</option>
                    {CONDITIONS.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}+
                      </option>
                    ))}
                  </Select>
                </div>
                {wants.length > 1 && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() => removeWant(index)}
                    aria-label="Remove preference"
                    className="text-destructive hover:bg-destructive-soft"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="flex items-center justify-end gap-3">
        <Button type="button" variant="outline" onClick={() => router.back()}>
          Cancel
        </Button>
        <Button type="submit" size="lg" disabled={submitting || uploading} id="submit-listing-btn">
          {submitting
            ? mode === "create"
              ? "Publishing..."
              : "Saving changes..."
            : mode === "create"
            ? "Publish listing"
            : "Save changes"}
        </Button>
      </div>
    </form>
  );
}
