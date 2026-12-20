"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell, CheckCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatRelativeDate } from "@/lib/utils";
import type { AppNotification, NotificationListResponse } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";

export function NotificationBell() {
  const { user, session } = useAuth();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  const loadNotifications = useCallback(async () => {
    if (!user || !session?.access_token) return;
    try {
      const data = await apiFetch<NotificationListResponse>("/notifications?limit=10", {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setItems(data.items);
      setUnread(data.unread_count);
    } catch {
      // Non-fatal in navbar
    }
  }, [user, session?.access_token]);

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 30000);
    return () => clearInterval(timer);
  }, [loadNotifications]);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const handleMarkRead = async (notif: AppNotification) => {
    if (!notif.is_read && session?.access_token) {
      await apiFetch(`/notifications/${notif.id}/read`, {
        method: "PATCH",
        requireAuth: true,
        accessToken: session.access_token,
      });
      setItems((prev) => prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n)));
      setUnread((prev) => Math.max(0, prev - 1));
    }
    setOpen(false);
  };

  const handleReadAll = async () => {
    if (!session?.access_token) return;
    await apiFetch("/notifications/read-all", {
      method: "POST",
      requireAuth: true,
      accessToken: session.access_token,
    });
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnread(0);
  };

  if (!user) return null;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          if (!open) loadNotifications();
        }}
        aria-label="Notifications"
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg text-foreground hover:bg-muted transition-colors cursor-pointer"
      >
        <Bell className="h-4.5 w-4.5" />
        {unread > 0 && (
          <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 overflow-hidden rounded-2xl border border-border bg-card shadow-xl z-50">
          <div className="flex items-center justify-between border-b border-border px-4 py-3">
            <span className="font-heading text-sm font-bold text-foreground">Notifications</span>
            {unread > 0 && (
              <button
                type="button"
                onClick={handleReadAll}
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline cursor-pointer"
              >
                <CheckCheck className="h-3.5 w-3.5" /> Mark all read
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-border/70">
            {items.length === 0 ? (
              <p className="px-4 py-8 text-center text-xs text-muted-foreground">
                No notifications yet. Matches and trade updates will appear here.
              </p>
            ) : (
              items.map((notif) => (
                <Link
                  key={notif.id}
                  href={notif.link_url || "/dashboard/trades"}
                  onClick={() => handleMarkRead(notif)}
                  className={`block px-4 py-3 transition-colors hover:bg-muted/60 ${
                    !notif.is_read ? "bg-sage-soft/35" : ""
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-semibold text-foreground">{notif.title}</p>
                    {!notif.is_read && (
                      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-accent" />
                    )}
                  </div>
                  {notif.body && (
                    <p className="mt-0.5 text-xs text-muted-foreground line-clamp-2">{notif.body}</p>
                  )}
                  <p className="mt-1 text-[10px] text-muted-foreground/80">
                    {formatRelativeDate(notif.created_at)}
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
