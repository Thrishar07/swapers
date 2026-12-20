import Link from "next/link";
import {
  ArrowLeftRight,
  ArrowRight,
  Compass,
  Repeat2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { CyclePreview } from "@/components/landing/cycle-preview";

const SHOWCASE_DIRECT = [
  {
    name: "Aarav",
    city: "Bengaluru",
    title: "Custom 75% Mechanical Keyboard",
    wants: "Wireless Headphones",
    image: "/images/swapers_keyboard.jpg",
  },
  {
    name: "Meera",
    city: "Bengaluru",
    title: "Wireless ANC Headphones",
    wants: "Mechanical Keyboard",
    image: "/images/swapers_headphones.jpg",
  },
];

const STEPS = [
  {
    number: "01",
    title: "List what sits unused",
    description:
      "Snap clear photos, note the item condition, and add one or more things you actually want in return.",
    icon: Compass,
  },
  {
    number: "02",
    title: "Discover mutual or cycle matches",
    description:
      "Swapers spots both classic 1-to-1 trades and smart 3–5 person cycles when direct swaps don't line up.",
    icon: Repeat2,
  },
  {
    number: "03",
    title: "Agree, meet safely, and swap",
    description:
      "Nothing reserves until every participant approves. Meet in a public spot, inspect items, and trade with zero cash.",
    icon: ShieldCheck,
  },
];

export default function LandingPage() {
  return (
    <div className="overflow-x-clip">
      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 pt-14 pb-20 sm:px-6 lg:px-8 lg:pt-20 lg:pb-24">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="lg:col-span-6 space-y-6">
            <h1 className="font-heading text-4xl font-extrabold tracking-tight text-foreground sm:text-5xl lg:text-[3.5rem] lg:leading-[1.08]">
              Your unused things. Someone else&apos;s next favorite thing.
            </h1>

            <p className="max-w-xl text-base sm:text-lg text-muted-foreground leading-relaxed">
              Swapers is a community barter marketplace where you exchange belongings directly—or
              through graph-powered multi-person cycles—without spending money.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link href="/marketplace">
                <Button size="lg" id="hero-browse-btn">
                  Explore marketplace
                  <ArrowRight className="h-4.5 w-4.5" />
                </Button>
              </Link>
              <Link href="/listings/new">
                <Button size="lg" variant="outline" id="hero-list-btn">
                  List an item
                </Button>
              </Link>
            </div>

            <dl className="grid grid-cols-3 gap-6 border-t border-border pt-6 max-w-md">
              <div>
                <dt className="text-xs font-medium text-muted-foreground">Cash needed</dt>
                <dd className="font-heading text-2xl font-bold text-foreground mt-0.5">₹0</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">Swap modes</dt>
                <dd className="font-heading text-2xl font-bold text-foreground mt-0.5">1:1 &amp; N-way</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-muted-foreground">Cycle size</dt>
                <dd className="font-heading text-2xl font-bold text-foreground mt-0.5">3–5 people</dd>
              </div>
            </dl>
          </div>

          <div className="lg:col-span-6">
            <div className="relative rounded-3xl border border-border bg-card p-4 sm:p-5 shadow-[0_18px_50px_rgba(24,26,23,0.06)]">
              <div className="grid gap-4 sm:grid-cols-2">
                {SHOWCASE_DIRECT.map((item) => (
                  <div
                    key={item.title}
                    className="overflow-hidden rounded-2xl border border-border bg-background"
                  >
                    <div className="relative aspect-[4/3] w-full overflow-hidden bg-muted">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={item.image}
                        alt={item.title}
                        className="h-full w-full object-cover"
                      />
                      <span className="absolute left-2.5 top-2.5 rounded-full bg-card/92 px-2.5 py-0.5 text-[11px] font-semibold text-foreground backdrop-blur-sm">
                        {item.name} · {item.city}
                      </span>
                    </div>
                    <div className="p-3.5 space-y-1.5">
                      <p className="font-heading text-sm font-bold text-foreground line-clamp-1">
                        {item.title}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Wants <strong className="text-foreground">{item.wants}</strong>
                      </p>
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-4 flex items-center justify-between gap-3 rounded-2xl bg-sage-soft px-4 py-3 text-sm text-primary">
                <div className="flex items-center gap-2 font-medium">
                  <ArrowLeftRight className="h-4.5 w-4.5 shrink-0" />
                  <span>Direct mutual match found</span>
                </div>
                <span className="text-xs font-semibold">Both sides satisfied</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-y border-border bg-card py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl space-y-3">
            <p className="text-xs font-semibold uppercase tracking-widest text-accent">
              How Swapers works
            </p>
            <h2 className="font-heading text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
              Built for real exchanges, not endless haggling.
            </h2>
            <p className="text-muted-foreground leading-relaxed">
              Every listing pairs what you offer with what you need so compatible trades surface
              automatically.
            </p>
          </div>

          <div className="mt-12 grid gap-8 md:grid-cols-3">
            {STEPS.map((step) => {
              const Icon = step.icon;
              return (
                <div
                  key={step.number}
                  className="flex flex-col rounded-2xl border border-border bg-background p-6 space-y-4"
                >
                  <div className="flex items-center justify-between">
                    <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-sage-soft text-primary">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="font-heading text-sm font-bold text-muted-foreground">
                      {step.number}
                    </span>
                  </div>
                  <div className="space-y-1.5">
                    <h3 className="font-heading text-lg font-bold text-foreground">{step.title}</h3>
                    <p className="text-sm text-muted-foreground leading-relaxed">
                      {step.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Multi-Person Barter Cycles Highlight */}
      <section id="multi-person" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 space-y-10">
        <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-6">
          <div className="max-w-2xl space-y-3">
            <p className="text-xs font-semibold uppercase tracking-widest text-primary">
              Signature matching engine
            </p>
            <h2 className="font-heading text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
              When a 1-to-1 trade fails, a swap cycle closes the loop.
            </h2>
            <p className="text-muted-foreground leading-relaxed">
              Our NetworkX-powered graph engine discovers 3-to-5-person barter cycles where every
              person gives what they don&apos;t need and receives what they actually asked for.
            </p>
          </div>
          <Link href="/register">
            <Button variant="accent" size="lg">
              <Sparkles className="h-4 w-4" />
              Join the community
            </Button>
          </Link>
        </div>

        <CyclePreview />
      </section>

      {/* Bottom CTA */}
      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="rounded-3xl bg-primary px-6 py-14 sm:px-12 text-center text-primary-foreground space-y-5">
          <h2 className="font-heading text-3xl font-bold tracking-tight sm:text-4xl">
            Give your spare gear a second story.
          </h2>
          <p className="mx-auto max-w-xl text-sm sm:text-base text-primary-foreground/80">
            Browse local listings right away or create a free account to post items and bookmark
            finds.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link href="/register">
              <Button size="lg" className="bg-white text-primary hover:bg-muted">
                Create free account
              </Button>
            </Link>
            <Link href="/marketplace">
              <Button
                size="lg"
                variant="outline"
                className="border-white/30 bg-transparent text-white hover:bg-white/10"
              >
                Browse listings
              </Button>
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
