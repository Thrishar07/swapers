"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ShieldAlert, ShieldCheck, Trash2, Users } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/constants";
import type { AdminStats } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

interface AdminUserRow {
  id: string;
  display_name: string;
  city: string;
  role: string;
  reputation_score: number;
  completed_trades_count: number;
  is_suspended: boolean;
  created_at: string;
}

interface AdminReportRow {
  id: string;
  reporter_name: string;
  target_type: string;
  target_id: string;
  reason: string;
  details: string;
  status: string;
  created_at: string;
}

export default function AdminDashboardPage() {
  const { user, profile, session, loading: authLoading } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [reports, setReports] = useState<AdminReportRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [s, u, r] = await Promise.all([
        apiFetch<AdminStats>("/admin/stats", { requireAuth: true, accessToken: session.access_token }),
        apiFetch<AdminUserRow[]>("/admin/users", { requireAuth: true, accessToken: session.access_token }),
        apiFetch<AdminReportRow[]>("/admin/reports", { requireAuth: true, accessToken: session.access_token }),
      ]);
      setStats(s);
      setUsers(u);
      setReports(r);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin access required.");
    } finally {
      setLoading(false);
    }
  }, [session?.access_token]);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setLoading(false);
      return;
    }
    loadAll();
  }, [authLoading, user, loadAll]);

  const toggleSuspend = async (uid: string, next: boolean) => {
    if (!session?.access_token) return;
    try {
      await apiFetch(`/admin/users/${uid}/suspend`, {
        method: "PATCH",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({ is_suspended: next }),
      });
      loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update account status.");
    }
  };

  const resolveReport = async (rid: string, status: "resolved" | "dismissed", removeListing = false) => {
    if (!session?.access_token) return;
    try {
      await apiFetch(`/admin/reports/${rid}`, {
        method: "PATCH",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({
          status,
          admin_note: removeListing ? "Listing removed by moderator" : `Marked ${status}`,
          remove_target_listing: removeListing,
        }),
      });
      loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update report.");
    }
  };

  if (!authLoading && (!user || (profile && !["admin", "moderator"].includes(profile.role)))) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <ShieldAlert className="mx-auto h-10 w-10 text-destructive" />
        <h1 className="font-heading text-2xl font-bold">Admin access required</h1>
        <p className="text-sm text-muted-foreground">
          This moderation dashboard is restricted to accounts with <code className="font-mono">admin</code> or{" "}
          <code className="font-mono">moderator</code> roles enforced by the FastAPI backend.
        </p>
        <Link href="/dashboard">
          <Button variant="outline">Back to dashboard</Button>
        </Link>
      </div>
    );
  }

  const maxCat = Math.max(1, ...Object.values(stats?.listings_by_category || {}));

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="space-y-1">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-primary">
          <ShieldCheck className="h-4 w-4" /> Moderation &amp; Analytics
        </div>
        <h1 className="font-heading text-3xl font-bold">Admin dashboard</h1>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-3 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {loading || !stats ? (
        <Skeleton className="h-48 rounded-2xl" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Registered users</p>
              <p className="font-heading text-3xl font-bold mt-1">{stats.total_users}</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Active listings</p>
              <p className="font-heading text-3xl font-bold mt-1">{stats.active_listings}</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Completed swaps</p>
              <p className="font-heading text-3xl font-bold mt-1">{stats.completed_trades}</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Open reports</p>
              <p className="font-heading text-3xl font-bold mt-1 text-accent">{stats.open_reports}</p>
            </Card>
          </div>

          {/* Category analytics */}
          <Card className="p-6 space-y-4">
            <h2 className="font-heading text-lg font-bold">Active listings by category</h2>
            <div className="space-y-2.5">
              {Object.entries(stats.listings_by_category).map(([cat, count]) => (
                <div key={cat} className="grid grid-cols-[160px_1fr_40px] items-center gap-3 text-xs">
                  <span className="font-medium text-foreground truncate">{CATEGORY_LABELS[cat] || cat}</span>
                  <div className="h-2.5 rounded-full bg-muted overflow-hidden">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${Math.round((count / maxCat) * 100)}%` }}
                    />
                  </div>
                  <span className="text-right font-semibold text-muted-foreground">{count}</span>
                </div>
              ))}
            </div>
          </Card>

          {/* Reports Queue */}
          <Card className="p-6 space-y-4">
            <h2 className="font-heading text-lg font-bold">Reported listings &amp; users</h2>
            {reports.length === 0 ? (
              <p className="text-sm text-muted-foreground">No moderation reports filed.</p>
            ) : (
              <div className="space-y-3">
                {reports.map((r) => (
                  <div key={r.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-border p-4">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Badge variant={r.status === "open" ? "accent" : "outline"}>{r.status}</Badge>
                        <Badge variant="outline">{r.target_type}</Badge>
                        <span className="text-sm font-bold">{r.reason}</span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Reported by {r.reporter_name} {r.details ? `· ${r.details}` : ""}
                      </p>
                    </div>
                    {r.status === "open" && (
                      <div className="flex flex-wrap gap-2">
                        {r.target_type === "listing" && (
                          <Button size="sm" variant="destructive" onClick={() => resolveReport(r.id, "resolved", true)}>
                            <Trash2 className="h-3.5 w-3.5" /> Remove listing
                          </Button>
                        )}
                        <Button size="sm" variant="outline" onClick={() => resolveReport(r.id, "dismissed")}>
                          Dismiss
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Users Table */}
          <Card className="p-6 space-y-4 overflow-x-auto">
            <h2 className="flex items-center gap-2 font-heading text-lg font-bold">
              <Users className="h-5 w-5 text-primary" /> User management
            </h2>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">City</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Swaps</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-3 pr-4 font-semibold text-foreground">{u.display_name}</td>
                    <td className="py-3 pr-4 text-muted-foreground">{u.city || "—"}</td>
                    <td className="py-3 pr-4"><Badge variant="outline">{u.role}</Badge></td>
                    <td className="py-3 pr-4">{u.completed_trades_count}</td>
                    <td className="py-3 pr-4">
                      <Badge variant={u.is_suspended ? "destructive" : "sage"}>
                        {u.is_suspended ? "suspended" : "active"}
                      </Badge>
                    </td>
                    <td className="py-3 text-right">
                      {u.role !== "admin" && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => toggleSuspend(u.id, !u.is_suspended)}
                        >
                          {u.is_suspended ? "Reinstate" : "Suspend"}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
