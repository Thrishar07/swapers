import * as React from "react";
import { cn } from "@/lib/utils";

type BadgeVariant = "default" | "sage" | "accent" | "outline" | "destructive";

const badgeVariants: Record<BadgeVariant, string> = {
  default: "bg-muted text-foreground",
  sage: "bg-sage-soft text-primary",
  accent: "bg-accent-soft text-accent-foreground",
  outline: "border border-border bg-transparent text-muted-foreground",
  destructive: "bg-destructive-soft text-destructive",
};

export function Badge({
  className,
  variant = "default",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { variant?: BadgeVariant }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium tracking-tight",
        badgeVariants[variant],
        className
      )}
      {...props}
    />
  );
}

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-border bg-card text-card-foreground shadow-[0_1px_2px_rgba(24,26,23,0.04)]",
        className
      )}
      {...props}
    />
  );
}

export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("animate-pulse rounded-lg bg-muted", className)}
      {...props}
    />
  );
}
