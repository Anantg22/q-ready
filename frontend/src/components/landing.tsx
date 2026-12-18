import { Zap } from "lucide-react";

import { Button } from "@/components/ui/button";

export function Landing({ onStart, onDemo, disabled }: { onStart: () => void; onDemo: () => void; disabled: boolean }) {
  return (
    <section className="mb-6 overflow-hidden rounded-md border border-border bg-[#07111f]">
      <div className="grid gap-6 p-6 lg:grid-cols-[1.2fr_0.8fr] lg:p-8">
        <div>
          <div className="mb-4 inline-flex items-center gap-2 rounded-md border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs text-cyan-100">
            <Zap className="h-3.5 w-3.5" aria-hidden="true" />
            Scanner-backed quantum readiness
          </div>
          <h2 className="max-w-3xl text-4xl font-semibold leading-tight tracking-normal md:text-5xl">
            Know What Your Encryption Becomes in a Post-Quantum World.
          </h2>
          <p className="mt-4 max-w-3xl text-base leading-7 text-muted-foreground">
            Q-Ready scans your public cryptographic footprint, identifies future quantum exposure, and turns technical
            findings into a prioritized migration roadmap.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Button type="button" onClick={onStart}>
              Start Assessment
            </Button>
            <Button type="button" variant="secondary" onClick={onDemo} disabled={disabled}>
              Explore Demo
            </Button>
          </div>
        </div>
        <div className="grid gap-3 text-sm">
          {[
            [
              "Discover",
              "Inventory public websites, APIs, certificates, TLS posture, and exposed classical cryptography.",
            ],
            ["Quantify", "Convert evidence into deterministic risk scores and HNDL exposure indicators."],
            ["Prepare", "Use structured findings as the input for migration planning and governance alignment."],
          ].map(([title, body]) => (
            <div key={title} className="rounded-md border border-border bg-card p-4">
              <p className="font-semibold text-cyan-100">{title}</p>
              <p className="mt-2 leading-6 text-muted-foreground">{body}</p>
            </div>
          ))}
          <div className="rounded-md border border-amber-300/30 bg-amber-300/10 p-4 text-amber-50">
            <p className="font-semibold">HNDL in plain English</p>
            <p className="mt-2 leading-6 text-amber-100/80">
              Encrypted traffic collected today may matter later when sensitive data needs long-term confidentiality and
              relies on quantum-sensitive public-key cryptography.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
