"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Bell, CheckCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatRelativeDate } from "@/lib/utils";
import type { AppNotification, NotificationListResponse } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/surface";

export default function NotificationsPage() {
  const { user, session, loading: authLoading } = useAuth();
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [onlyUnread, setOnlyUnread] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    try {
      const data = await apiFetch<NotificationListResponse>("/notifications?limit=50", {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setItems(data.items);
      setUnread(data.unread_count);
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
    load();
  }, [authLoading, user, load]);

  const markOne = async (id: string) => {
    if (!session?.access_token) return;
    await apiFetch(`/notifications/${id}/read`, {
      method: "PATCH",
      requireAuth: true,
      accessToken: session.access_token,
    });
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnread((c) => Math.max(0, c - 1));
  };

  const markAll = async () => {
    if (!session?.access_token) return;
    await apiFetch("/notifications/read-all", {
      method: "POST",
      requireAuth: true,
      accessToken: session.access_token,
    });
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnread(0);
  };

  const shown = onlyUnread ? items.filter((n) => !n.is_read) : items;

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <Link href="/dashboard" className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-primary">
        <ArrowLeft className="h-4 w-4" /> Back to dashboard
      </Link>

      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-heading text-3xl font-bold">Notifications</h1>
          <p className="text-sm text-muted-foreground">
            {unread} unread alert{unread === 1 ? "" : "s"} across matches, cycles, trades, and chat.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant={onlyUnread ? "default" : "outline"} size="sm" onClick={() => setOnlyUnread((v) => !v)}>
            {onlyUnread ? "Showing unread" : "Unread only"}
          </Button>
          {unread > 0 && (
            <Button variant="outline" size="sm" onClick={markAll}>
              <CheckCheck className="h-4 w-4" /> Mark all read
            </Button>
          )}
        </div>
      </div>

      {loading ? (
        <Skeleton className="h-48 rounded-2xl" />
      ) : shown.length === 0 ? (
        <Card className="p-12 text-center space-y-2 border-dashed">
          <Bell className="mx-auto h-8 w-8 text-muted-foreground/50" />
          <p className="text-sm font-medium">You&apos;re all caught up!</p>
        </Card>
      ) : (
        <Card className="divide-y divide-border overflow-hidden">
          {shown.map((n) => (
            <Link
              key={n.id}
              href={n.link_url || "/dashboard"}
              onClick={() => {
                if (!n.is_read) markOne(n.id);
              }}
              className={`block p-4 transition-colors hover:bg-muted/60 ${!n.is_read ? "bg-sage-soft/35" : ""}`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{n.type.replace("_", " ")}</Badge>
                    <p className="text-sm font-semibold text-foreground">{n.title}</p>
                  </div>
                  {n.body && <p className="text-xs text-muted-foreground">{n.body}</p>}
                </div>
                <span className="shrink-0 text-[11px] text-muted-foreground">
                  {formatRelativeDate(n.created_at)}
                </span>
              </div>
            </Link>
          ))}
        </Card>
      )}
    </div>
  );
}
