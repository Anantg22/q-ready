import {
  Activity,
  ClipboardList,
  FileText,
  Gauge,
  LayoutDashboard,
  LockKeyhole,
  Map,
  Menu,
  Settings,
  ShieldCheck,
  Truck,
  X,
} from "lucide-react";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { View } from "@/lib/options";

export const nav: { id: View; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "assets", label: "Assets", icon: LockKeyhole },
  { id: "findings", label: "Findings", icon: Activity },
  { id: "risk", label: "Quantum Risk", icon: Gauge },
  { id: "roadmap", label: "Migration Roadmap", icon: Map },
  { id: "governance", label: "Governance Alignment", icon: ClipboardList },
  { id: "vendors", label: "Vendor Readiness", icon: Truck },
  { id: "pqc", label: "Quantum-Safe Payments", icon: ShieldCheck },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "settings", label: "Settings", icon: Settings },
];

function NavList({ view, onSelect }: { view: View; onSelect: (view: View) => void }) {
  return (
    <nav className="mt-10 space-y-1" aria-label="Main">
      {nav.map((item) => (
        <Button
          key={item.id}
          type="button"
          variant={view === item.id ? "secondary" : "ghost"}
          className="w-full justify-start gap-3"
          aria-current={view === item.id ? "page" : undefined}
          onClick={() => onSelect(item.id)}
        >
          <item.icon className="h-4 w-4" aria-hidden="true" />
          {item.label}
        </Button>
      ))}
    </nav>
  );
}

/** Fixed sidebar from xl up; below that, a slide-in drawer opened from the header's menu button. */
export function Sidebar({
  view,
  onSelect,
  mobileOpen,
  onClose,
}: {
  view: View;
  onSelect: (view: View) => void;
  mobileOpen: boolean;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen, onClose]);

  return (
    <>
      <aside className="hidden w-72 shrink-0 border-r border-border bg-[#07111f] px-5 py-6 xl:block">
        <Brand />
        <NavList view={view} onSelect={onSelect} />
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 xl:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button type="button" className="absolute inset-0 bg-black/60" aria-label="Close menu" onClick={onClose} />
          <aside className="relative h-full w-72 max-w-[85vw] overflow-y-auto border-r border-border bg-[#07111f] px-5 py-6">
            <div className="flex items-start justify-between">
              <Brand />
              <Button type="button" variant="ghost" className="w-10 px-0" aria-label="Close menu" onClick={onClose}>
                <X className="h-5 w-5" aria-hidden="true" />
              </Button>
            </div>
            <NavList
              view={view}
              onSelect={(next) => {
                onSelect(next);
                onClose();
              }}
            />
          </aside>
        </div>
      )}
    </>
  );
}

export function MenuButton({ onClick }: { onClick: () => void }) {
  return (
    <Button
      type="button"
      variant="ghost"
      className="w-10 shrink-0 px-0 xl:hidden"
      aria-label="Open menu"
      onClick={onClick}
    >
      <Menu className="h-5 w-5" aria-hidden="true" />
    </Button>
  );
}

export function Brand() {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-10 w-10 items-center justify-center rounded-md border border-cyan-400/30 bg-cyan-400/10">
        <ShieldCheck className="h-5 w-5 text-cyan-300" aria-hidden="true" />
      </div>
      <div>
        <p className="text-lg font-semibold tracking-normal">Q-Ready</p>
        <p className="text-xs text-muted-foreground">Quantum readiness audit</p>
      </div>
    </div>
  );
}
