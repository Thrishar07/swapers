"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, CheckCircle2, ImagePlus } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { apiFetch, ApiError } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input, Label, Select, Textarea } from "@/components/ui/form-controls";
import { Card } from "@/components/ui/surface";

export default function SettingsPage() {
  const { user, session, profile, refreshProfile } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [bio, setBio] = useState("");
  const [city, setCity] = useState("");
  const [contactPref, setContactPref] = useState<"in_app" | "email" | "phone">("in_app");
  const [avatarUrl, setAvatarUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!profile) return;
    setDisplayName(profile.display_name || "");
    setBio(profile.bio || "");
    setCity(profile.city || "");
    setContactPref(profile.contact_preference || "in_app");
    setAvatarUrl(profile.avatar_url);
  }, [profile]);

  const handleAvatarUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !user) return;
    setError(null);
    const supabase = createClient();
    if (!supabase) {
      setError("Supabase Storage is not configured yet.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setError("Profile photo must be smaller than 2 MB.");
      return;
    }
    setUploading(true);
    try {
      const ext = file.name.split(".").pop()?.toLowerCase() || "jpg";
      const path = `${user.id}/avatar-${Date.now()}.${ext}`;
      const { error: uploadErr } = await supabase.storage
        .from("avatars")
        .upload(path, file, { upsert: true });
      if (uploadErr) throw new Error(uploadErr.message);
      const { data } = supabase.storage.from("avatars").getPublicUrl(path);
      setAvatarUrl(data.publicUrl);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload profile photo.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSavedMsg(null);
    setSaving(true);
    try {
      await apiFetch("/profiles/me", {
        method: "PATCH",
        requireAuth: true,
        accessToken: session?.access_token,
        body: JSON.stringify({
          display_name: displayName.trim(),
          bio: bio.trim(),
          city: city.trim(),
          contact_preference: contactPref,
          avatar_url: avatarUrl,
        }),
      });
      await refreshProfile();
      setSavedMsg("Profile settings updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save profile changes.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link
        href="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary"
      >
        <ArrowLeft className="h-4 w-4" /> Back to dashboard
      </Link>

      <div className="space-y-1">
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
          Profile &amp; settings
        </h1>
        <p className="text-sm text-muted-foreground">
          Keep your profile trustworthy so swap partners feel confident trading with you.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {savedMsg && (
        <div className="flex items-center gap-2 rounded-xl bg-sage-soft px-4 py-3 text-sm font-medium text-primary">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{savedMsg}</span>
        </div>
      )}

      <Card className="p-6 sm:p-8">
        <form onSubmit={handleSave} className="space-y-6">
          <div className="flex items-center gap-5">
            {avatarUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={avatarUrl}
                alt="Profile avatar"
                className="h-18 w-18 rounded-full object-cover border border-border"
              />
            ) : (
              <span className="flex h-18 w-18 items-center justify-center rounded-full bg-sage-soft font-heading text-2xl font-bold text-primary">
                {(displayName || user?.email || "S").slice(0, 1).toUpperCase()}
              </span>
            )}
            <div className="space-y-1.5">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-input bg-background px-3.5 py-2 text-xs font-medium hover:bg-muted transition-colors">
                <ImagePlus className="h-4 w-4 text-primary" />
                {uploading ? "Uploading..." : "Change photo"}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  disabled={uploading}
                  onChange={handleAvatarUpload}
                  className="hidden"
                />
              </label>
              <p className="text-[11px] text-muted-foreground">JPEG, PNG, or WebP · Max 2 MB.</p>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="settings-name">Display name</Label>
              <Input
                id="settings-name"
                required
                minLength={2}
                maxLength={80}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="settings-city">City</Label>
              <Input
                id="settings-city"
                maxLength={100}
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="Bengaluru"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="settings-bio">Short bio</Label>
            <Textarea
              id="settings-bio"
              rows={3}
              maxLength={600}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="Share what kinds of items you usually trade and preferred meetup areas."
            />
          </div>

          <div className="space-y-1.5 max-w-xs">
            <Label htmlFor="settings-contact">Contact preference</Label>
            <Select
              id="settings-contact"
              value={contactPref}
              onChange={(e) => setContactPref(e.target.value as "in_app" | "email" | "phone")}
            >
              <option value="in_app">In-app messages (Recommended)</option>
              <option value="email">Email</option>
              <option value="phone">Phone</option>
            </Select>
          </div>

          <div className="flex items-center justify-between border-t border-border pt-5">
            {user && (
              <Link
                href={`/users/${user.id}`}
                className="text-xs font-medium text-primary hover:underline"
              >
                View public profile →
              </Link>
            )}
            <Button type="submit" disabled={saving || uploading}>
              {saving ? "Saving..." : "Save changes"}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
