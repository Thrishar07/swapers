"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, MessageSquare, Send } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { formatRelativeDate } from "@/lib/utils";
import type { ChatMessage, Conversation } from "@/types";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form-controls";
import { Badge, Card } from "@/components/ui/surface";

function MessagesInner() {
  const searchParams = useSearchParams();
  const initialConvId = searchParams.get("c");
  const { user, session, loading: authLoading } = useAuth();

  const [convs, setConvs] = useState<Conversation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(initialConvId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [body, setBody] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadConvs = useCallback(async () => {
    if (!session?.access_token) return;
    try {
      const data = await apiFetch<Conversation[]>("/conversations", {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setConvs(data);
      if (!selectedId && data.length > 0) {
        setSelectedId(initialConvId || data[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load conversations.");
    }
  }, [session?.access_token, selectedId, initialConvId]);

  const loadMessages = useCallback(async (convId: string) => {
    if (!session?.access_token) return;
    try {
      const data = await apiFetch<ChatMessage[]>(`/conversations/${convId}/messages`, {
        requireAuth: true,
        accessToken: session.access_token,
      });
      setMessages(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load messages.");
    }
  }, [session?.access_token]);

  useEffect(() => {
    if (authLoading || !user) return;
    loadConvs();
  }, [authLoading, user, loadConvs]);

  useEffect(() => {
    if (!selectedId || !user) return;
    loadMessages(selectedId);

    // Subscribe via Supabase Realtime when configured, plus lightweight fallback poll
    const supabase = createClient();
    const timer = setInterval(() => loadMessages(selectedId), 6000);
    if (!supabase) return () => clearInterval(timer);

    const channel = supabase
      .channel(`conv-${selectedId}`)
      .on(
        "postgres_changes",
        {
          event: "INSERT",
          schema: "public",
          table: "messages",
          filter: `conversation_id=eq.${selectedId}`,
        },
        () => {
          loadMessages(selectedId);
        }
      )
      .subscribe();

    return () => {
      clearInterval(timer);
      supabase.removeChannel(channel);
    };
  }, [selectedId, user, loadMessages]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId || !body.trim() || !session?.access_token) return;
    setSending(true);
    setError(null);
    try {
      const msg = await apiFetch<ChatMessage>(`/conversations/${selectedId}/messages`, {
        method: "POST",
        requireAuth: true,
        accessToken: session.access_token,
        body: JSON.stringify({ body: body.trim() }),
      });
      setMessages((prev) => [...prev, msg]);
      setBody("");
      loadConvs();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send message.");
    } finally {
      setSending(false);
    }
  };

  if (!authLoading && !user) {
    return (
      <div className="mx-auto max-w-lg px-4 py-20 text-center space-y-4">
        <h1 className="font-heading text-2xl font-bold">Messages</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to chat with trade partners and coordinate multi-person cycle handoffs.
        </p>
        <Link href="/login?next=/dashboard/messages">
          <Button>Sign in</Button>
        </Link>
      </div>
    );
  }

  const activeConv = convs.find((c) => c.id === selectedId);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <Link href="/dashboard" className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-primary mb-1">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to dashboard
          </Link>
          <h1 className="font-heading text-3xl font-bold">Messages</h1>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-destructive/25 bg-destructive-soft px-4 py-2.5 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-12 min-h-[540px]">
        <Card className="md:col-span-4 p-3 space-y-1.5 overflow-y-auto max-h-[600px]">
          {convs.length === 0 ? (
            <div className="p-8 text-center space-y-2 text-muted-foreground">
              <MessageSquare className="mx-auto h-7 w-7 opacity-40" />
              <p className="text-xs">No conversations yet. Message a user from their profile, trade, or swap cycle.</p>
            </div>
          ) : (
            convs.map((conv) => (
              <button
                key={conv.id}
                type="button"
                onClick={() => setSelectedId(conv.id)}
                className={`w-full rounded-xl p-3 text-left transition-colors cursor-pointer ${
                  conv.id === selectedId ? "bg-sage-soft text-primary" : "hover:bg-muted"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-heading text-sm font-bold text-foreground">
                    {conv.title || conv.participants.map((p) => p.display_name).join(", ")}
                  </span>
                  <Badge variant="outline">{conv.conversation_type}</Badge>
                </div>
                {conv.last_message && (
                  <p className="mt-1 truncate text-xs text-muted-foreground">
                    {conv.last_message.body}
                  </p>
                )}
              </button>
            ))
          )}
        </Card>

        <Card className="md:col-span-8 flex flex-col overflow-hidden max-h-[600px]">
          {activeConv ? (
            <>
              <div className="border-b border-border px-5 py-3.5 flex items-center justify-between">
                <div>
                  <h2 className="font-heading text-base font-bold">{activeConv.title}</h2>
                  <p className="text-xs text-muted-foreground">
                    {activeConv.participants.map((p) => p.display_name).join(", ")}
                  </p>
                </div>
                <Badge variant="sage">{activeConv.conversation_type}</Badge>
              </div>

              <div className="flex-1 overflow-y-auto p-5 space-y-3 bg-background/50">
                {messages.length === 0 ? (
                  <p className="py-16 text-center text-xs text-muted-foreground">
                    Say hello and suggest a safe public meetup spot!
                  </p>
                ) : (
                  messages.map((m) => {
                    const mine = m.sender_id === user?.id;
                    return (
                      <div key={m.id} className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
                        <span className="mb-1 text-[10px] text-muted-foreground">
                          {mine ? "You" : m.sender?.display_name || "Member"} ·{" "}
                          {formatRelativeDate(m.created_at)}
                        </span>
                        <div
                          className={`max-w-[78%] rounded-2xl px-4 py-2.5 text-sm ${
                            mine
                              ? "bg-primary text-primary-foreground"
                              : "border border-border bg-card text-foreground"
                          }`}
                        >
                          {m.body}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>

              <form onSubmit={handleSend} className="border-t border-border p-3.5 flex gap-2">
                <Input
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Write a message..."
                  maxLength={2000}
                />
                <Button type="submit" disabled={sending || !body.trim()}>
                  <Send className="h-4 w-4" /> Send
                </Button>
              </form>
            </>
          ) : (
            <div className="flex flex-1 items-center justify-center p-10 text-sm text-muted-foreground">
              Select a conversation to view messages.
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

export default function MessagesPage() {
  return (
    <Suspense>
      <MessagesInner />
    </Suspense>
  );
}
