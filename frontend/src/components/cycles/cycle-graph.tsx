"use client";

import React from "react";
import type { CycleParticipant } from "@/types";

interface CycleGraphProps {
  participants: CycleParticipant[];
  currentUserId?: string;
}

export function CycleGraph({ participants, currentUserId }: CycleGraphProps) {
  const ordered = [...participants].sort((a, b) => a.hop_order - b.hop_order);
  const n = ordered.length;
  const cx = 260;
  const cy = 195;
  const radius = n <= 3 ? 128 : 138;

  const positions = ordered.map((_, idx) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * idx) / n;
    return {
      x: cx + radius * Math.cos(angle),
      y: cy + radius * Math.sin(angle),
    };
  });

  const strokeForDecision = (decision: string) => {
    if (decision === "accepted") return "#145345";
    if (decision === "rejected") return "#b42318";
    return "#c96a3b";
  };

  return (
    <div className="w-full overflow-x-auto rounded-2xl border border-border bg-background/70 p-3">
      <svg
        viewBox="0 0 520 390"
        className="mx-auto w-full max-w-[540px]"
        role="img"
        aria-label={`${n}-person barter exchange cycle graph`}
      >
        <defs>
          <marker
            id="swap-arrow"
            viewBox="0 0 10 10"
            refX="8.5"
            refY="5"
            markerWidth="6.5"
            markerHeight="6.5"
            orient="auto-start-reverse"
          >
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#145345" />
          </marker>
        </defs>

        {/* Directed edges with score pill */}
        {ordered.map((p, idx) => {
          const nextIdx = (idx + 1) % n;
          const a = positions[idx];
          const b = positions[nextIdx];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const dist = Math.hypot(dx, dy) || 1;
          const ux = dx / dist;
          const uy = dy / dist;
          const padStart = 58;
          const padEnd = 62;
          const x1 = a.x + ux * padStart;
          const y1 = a.y + uy * padStart;
          const x2 = b.x - ux * padEnd;
          const y2 = b.y - uy * padEnd;
          const mx = (x1 + x2) / 2;
          const my = (y1 + y2) / 2;

          return (
            <g key={`edge-${p.id}`}>
              <line
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#145345"
                strokeWidth="2.2"
                strokeOpacity="0.65"
                markerEnd="url(#swap-arrow)"
              />
              <rect
                x={mx - 24}
                y={my - 11}
                width="48"
                height="22"
                rx="11"
                fill="#ffffff"
                stroke="#e3e0d6"
              />
              <text
                x={mx}
                y={my + 4}
                textAnchor="middle"
                fill="#145345"
                fontSize="11"
                fontWeight="700"
              >
                {Math.round(p.edge_score * 100)}%
              </text>
            </g>
          );
        })}

        {/* Participant nodes */}
        {ordered.map((p, idx) => {
          const pos = positions[idx];
          const isMe = currentUserId && p.user_id === currentUserId;
          const ringColor = strokeForDecision(p.decision);
          const itemTitle = (p.offered_listing?.title || "Item").slice(0, 16);
          const userName = (p.user?.display_name || "Member").split(" ")[0];

          return (
            <g key={`node-${p.id}`}>
              <rect
                x={pos.x - 62}
                y={pos.y - 34}
                width="124"
                height="68"
                rx="16"
                fill={isMe ? "#e7f0ec" : "#ffffff"}
                stroke={ringColor}
                strokeWidth={isMe ? "2.8" : "2"}
              />
              <text
                x={pos.x}
                y={pos.y - 10}
                textAnchor="middle"
                fill="#181a17"
                fontSize="12"
                fontWeight="700"
              >
                {isMe ? `${userName} (You)` : userName}
              </text>
              <text
                x={pos.x}
                y={pos.y + 8}
                textAnchor="middle"
                fill="#5b6157"
                fontSize="10.5"
              >
                {itemTitle}
                {(p.offered_listing?.title || "").length > 16 ? "…" : ""}
              </text>
              <text
                x={pos.x}
                y={pos.y + 24}
                textAnchor="middle"
                fill={ringColor}
                fontSize="9.5"
                fontWeight="700"
              >
                {p.decision.toUpperCase()}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
