import Link from "next/link";
import { Repeat2, ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-border bg-card">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-4">
          <div className="md:col-span-2 space-y-3">
            <Link href="/" className="inline-flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Repeat2 className="h-4 w-4" />
              </span>
              <span className="font-heading text-lg font-bold tracking-tight">Swapers</span>
            </Link>
            <p className="max-w-md text-sm text-muted-foreground leading-relaxed">
              Your unused things. Someone else&apos;s next favorite thing. Exchange items directly
              or through multi-person swap cycles—zero cash changing hands.
            </p>
            <div className="inline-flex items-center gap-2 rounded-lg bg-sage-soft px-3 py-1.5 text-xs font-medium text-primary">
              <ShieldCheck className="h-4 w-4" />
              Meet in public places &amp; inspect items before confirming any swap.
            </div>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Explore
            </h3>
            <ul className="space-y-2 text-sm text-foreground/85">
              <li>
                <Link href="/marketplace" className="hover:text-primary transition-colors">
                  Browse marketplace
                </Link>
              </li>
              <li>
                <Link href="/listings/new" className="hover:text-primary transition-colors">
                  List an item
                </Link>
              </li>
              <li>
                <Link href="/dashboard/matches" className="hover:text-primary transition-colors">
                  Direct matches
                </Link>
              </li>
              <li>
                <Link href="/dashboard/cycles" className="hover:text-primary transition-colors">
                  Multi-person cycles
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Account
            </h3>
            <ul className="space-y-2 text-sm text-foreground/85">
              <li>
                <Link href="/login" className="hover:text-primary transition-colors">
                  Sign in
                </Link>
              </li>
              <li>
                <Link href="/register" className="hover:text-primary transition-colors">
                  Create account
                </Link>
              </li>
              <li>
                <Link href="/dashboard" className="hover:text-primary transition-colors">
                  Your dashboard
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-border pt-6 text-xs text-muted-foreground">
          <p>&copy; {new Date().getFullYear()} Swapers. Community barter marketplace.</p>
          <p>Approximate values are indicative only—Swapers never processes cash payments.</p>
        </div>
      </div>
    </footer>
  );
}
