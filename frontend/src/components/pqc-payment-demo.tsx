"use client";

import { useState } from "react";
import { CheckCircle2, Gauge, Play, ShieldCheck, XCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, PaymentDemo, PqcBenchmark, VerificationResult } from "@/lib/api";

function Verdict({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return ok ? (
    <span className="inline-flex items-center gap-1 text-sm font-medium text-emerald-300">
      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
      {yes}
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-sm font-medium text-red-300">
      <XCircle className="h-4 w-4" aria-hidden="true" />
      {no}
    </span>
  );
}

function VerificationRows({ result }: { result: VerificationResult }) {
  return (
    <ul className="space-y-1 text-sm">
      <li>
        ECDSA P-256: <Verdict ok={result.ecdsa_p256} yes="valid" no="invalid" />
      </li>
      <li>
        ML-DSA-65: <Verdict ok={result.ml_dsa_65} yes="valid" no="invalid" />
      </li>
      <li>
        Payment: <Verdict ok={result.accepted} yes="accepted" no="rejected" />
      </li>
    </ul>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
    </div>
  );
}

export function PqcPaymentDemo() {
  const [amount, setAmount] = useState("250000.00");
  const [tamperAmount, setTamperAmount] = useState("2500000.00");
  const [demo, setDemo] = useState<PaymentDemo | null>(null);
  const [benchmark, setBenchmark] = useState<PqcBenchmark | null>(null);
  const [busy, setBusy] = useState<"" | "demo" | "benchmark">("");
  const [error, setError] = useState("");

  async function runDemo() {
    setBusy("demo");
    setError("");
    setDemo(null);
    try {
      setDemo(await api.runPaymentDemo(amount, tamperAmount.trim() ? tamperAmount : null));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Demo failed");
    } finally {
      setBusy("");
    }
  }

  async function runBenchmark() {
    setBusy("benchmark");
    setError("");
    try {
      setBenchmark(await api.runPqcBenchmark(300));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Benchmark failed");
    } finally {
      setBusy("");
    }
  }

  const hndl = demo?.harvest_now_decrypt_later_simulation;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Quantum-safe payment message</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm leading-6 text-muted-foreground">
            A payment instruction is signed with a hybrid ECDSA P-256 + ML-DSA-65 signature (both must verify) and
            encrypted with a hybrid X25519 + ML-KEM-768 key. It stays secure as long as either the classical or the
            post-quantum algorithm holds.
          </p>
          <div className="flex flex-col gap-3 md:flex-row md:items-end">
            <label className="text-sm">
              <span className="text-muted-foreground">Amount (INR)</span>
              <input
                className="mt-1 block w-full rounded-md border border-border bg-background px-3 py-2"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
              />
            </label>
            <label className="text-sm">
              <span className="text-muted-foreground">Attacker changes amount to</span>
              <input
                className="mt-1 block w-full rounded-md border border-border bg-background px-3 py-2"
                value={tamperAmount}
                onChange={(e) => setTamperAmount(e.target.value)}
                placeholder="leave empty to skip"
              />
            </label>
            <Button type="button" onClick={runDemo} disabled={busy !== ""}>
              <Play className="h-4 w-4" aria-hidden="true" />
              {busy === "demo" ? "Running…" : "Run demo"}
            </Button>
          </div>
          {error && <p className="text-sm text-red-300">{error}</p>}
        </CardContent>
      </Card>

      {demo && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>1. Signed by the bank</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <VerificationRows result={demo.signature.verification} />
              <p className="text-xs text-muted-foreground">
                Signature size: {demo.signature.ecdsa_p256_bytes} B (ECDSA) + {demo.signature.ml_dsa_65_bytes} B
                (ML-DSA). Public keys: {demo.signature.ecdsa_p256_public_key_bytes} B +{" "}
                {demo.signature.ml_dsa_65_public_key_bytes} B.
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>2. Tampered in transit</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {demo.tamper_test ? (
                <>
                  <p className="text-sm">
                    Amount changed from ₹{demo.tamper_test.original} to ₹{demo.tamper_test.altered_to}.
                  </p>
                  <VerificationRows result={demo.tamper_test.verification} />
                </>
              ) : (
                <p className="text-sm text-muted-foreground">Tamper test skipped.</p>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>3. Recorded now, attacked later</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-muted-foreground">{hndl?.scenario}</p>
              <ul className="space-y-1 text-sm">
                <li>
                  Classical X25519 channel:{" "}
                  <Verdict ok={!hndl?.classical_only_channel_decrypted} yes="still secret" no="decrypted" />
                </li>
                <li>
                  Hybrid X25519 + ML-KEM:{" "}
                  <Verdict ok={!hndl?.hybrid_channel_decrypted} yes="still secret" no="decrypted" />
                </li>
              </ul>
              <p className="text-xs text-muted-foreground">
                ML-KEM ciphertext adds {demo.encryption.ml_kem_768_ciphertext_bytes} B per message. Recipient decrypted:{" "}
                {demo.encryption.recipient_decrypted_ok ? "yes" : "no"}.
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Does it slow payments down?</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <p className="text-sm leading-6 text-muted-foreground">
              Measures signing, verification and key establishment per payment on this server, classical versus hybrid.
            </p>
            <Button type="button" onClick={runBenchmark} disabled={busy !== ""}>
              <Gauge className="h-4 w-4" aria-hidden="true" />
              {busy === "benchmark" ? "Measuring…" : "Run benchmark"}
            </Button>
          </div>
          {benchmark && (
            <>
              <div className="grid gap-3 md:grid-cols-3">
                <Stat label="Classical, per payment" value={`${benchmark.per_payment_classical_ms.toFixed(2)} ms`} />
                <Stat label="Hybrid PQ, per payment" value={`${benchmark.per_payment_hybrid_ms.toFixed(2)} ms`} />
                <Stat
                  label="Hybrid payments / second / core"
                  value={benchmark.hybrid_payments_per_second_per_core?.toLocaleString("en-IN") ?? "-"}
                />
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-muted-foreground">
                    <tr>
                      <th className="py-2">Operation</th>
                      <th>Classical</th>
                      <th>Hybrid</th>
                      <th>Added</th>
                      <th>Bytes (classical → hybrid)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmark.rows.map((row) => (
                      <tr key={row.operation} className="border-t border-border">
                        <td className="py-2">{row.operation}</td>
                        <td>{row.classical_ms.toFixed(3)} ms</td>
                        <td>{row.hybrid_ms.toFixed(3)} ms</td>
                        <td>+{row.overhead_ms.toFixed(3)} ms</td>
                        <td>
                          {row.classical_bytes} → {row.hybrid_bytes}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-xs text-muted-foreground">{benchmark.note}</p>
            </>
          )}
        </CardContent>
      </Card>

      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <ShieldCheck className="h-4 w-4" aria-hidden="true" />
        Reference demonstration using FIPS 203 (ML-KEM) and FIPS 204 (ML-DSA). Keys are generated per request; not a
        production protocol.
      </p>
    </div>
  );
}
