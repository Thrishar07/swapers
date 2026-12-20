"use client";

import React, { useState } from "react";
import { Repeat2, ArrowRight } from "lucide-react";
import { Badge } from "@/components/ui/surface";

const CYCLE_NODES = [
  {
    user: "Aarav",
    city: "Indiranagar",
    has: "Commuter Bicycle",
    wants: "Laptop",
    image: "/images/swapers_bicycle.jpg",
    step: "01",
  },
  {
    user: "Ananya",
    city: "Koramangala",
    has: "Slim Aluminum Laptop",
    wants: "Mirrorless Camera",
    image: "/images/swapers_laptop.jpg",
    step: "02",
  },
  {
    user: "Meera",
    city: "HSR Layout",
    has: "Mirrorless Camera",
    wants: "Bicycle",
    image: "/images/swapers_camera.jpg",
    step: "03",
  },
];

export function CyclePreview() {
  const [activeIndex, setActiveIndex] = useState(0);

  return (
    <div className="rounded-3xl border border-border bg-card p-6 sm:p-8 shadow-[0_12px_40px_rgba(24,26,23,0.05)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-soft text-accent">
            <Repeat2 className="h-5 w-5" />
          </span>
          <div>
            <p className="font-heading text-sm font-bold text-foreground">
              Live Example: 3-Person Swap Cycle
            </p>
            <p className="text-xs text-muted-foreground">
              Aarav → Ananya → Meera → Aarav (everyone gets what they wanted)
            </p>
          </div>
        </div>
        <Badge variant="sage">Graph Cycle Engine</Badge>
      </div>

      <div className="mt-6 grid gap-5 md:grid-cols-3 relative">
        {CYCLE_NODES.map((node, index) => {
          const isActive = activeIndex === index;
          return (
            <button
              key={node.user}
              type="button"
              onMouseEnter={() => setActiveIndex(index)}
              onClick={() => setActiveIndex(index)}
              className={`group relative flex flex-col overflow-hidden rounded-2xl border text-left transition-all duration-200 cursor-pointer ${
                isActive
                  ? "border-primary bg-sage-soft/35 shadow-sm"
                  : "border-border bg-background/60 hover:border-primary/40"
              }`}
            >
              <div className="relative aspect-[4/3] w-full overflow-hidden bg-muted">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={node.image}
                  alt={node.has}
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.04]"
                />
                <span className="absolute left-3 top-3 rounded-full bg-card/92 px-2.5 py-0.5 text-xs font-semibold text-foreground backdrop-blur-sm">
                  {node.user} · {node.city}
                </span>
              </div>

              <div className="p-4 space-y-2">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                    Offers
                  </p>
                  <p className="font-heading text-sm font-bold text-foreground">{node.has}</p>
                </div>
                <div className="flex items-center gap-1.5 text-xs text-primary font-medium">
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-accent" />
                  <span>
                    Receives <strong>{node.wants}</strong>{" "}
                    from {CYCLE_NODES[(index + 1) % 3].user}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-center gap-2 rounded-xl bg-muted px-4 py-3 text-xs sm:text-sm font-medium text-foreground">
        <span className="rounded-md bg-card px-2.5 py-1 border border-border">
          Aarav gives <strong>Bicycle</strong>
        </span>
        <ArrowRight className="h-4 w-4 text-accent" />
        <span className="rounded-md bg-card px-2.5 py-1 border border-border">
          Ananya gives <strong>Laptop</strong>
        </span>
        <ArrowRight className="h-4 w-4 text-accent" />
        <span className="rounded-md bg-card px-2.5 py-1 border border-border">
          Meera gives <strong>Camera</strong>
        </span>
        <ArrowRight className="h-4 w-4 text-accent" />
        <span className="rounded-md bg-primary px-2.5 py-1 text-primary-foreground">
          Cycle closes cleanly
        </span>
      </div>
    </div>
  );
}
