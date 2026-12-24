import { FileText, Layers3 } from "lucide-react";

import { apiBaseUrl, Report } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty } from "@/components/common";

export function ReportsView({
  reports,
  generateReport,
  busy,
  cbomUrl,
}: {
  reports: Report[];
  generateReport: () => void;
  busy: boolean;
  cbomUrl: string | null;
}) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Reports</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
            <div>
              <p className="text-sm leading-6 text-muted-foreground">
                Generate a board-ready PDF from structured scanner evidence, deterministic risk scoring, HNDL analysis,
                governance mappings, and roadmap items. Optional AI is limited to narrative wording and cannot create
                findings, evidence, or scores.
              </p>
            </div>
            <Button type="button" onClick={generateReport} disabled={busy}>
              <FileText className="h-4 w-4" aria-hidden="true" />
              Generate Report
            </Button>
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Cryptography Bill of Materials (CBOM)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
            <p className="text-sm leading-6 text-muted-foreground">
              Export every observed protocol, key exchange, certificate and algorithm as a CycloneDX 1.6 CBOM, with NIST
              quantum security levels, post-quantum key-exchange status and Mosca migration deadlines per asset. This is
              the cryptographic inventory that RBI&apos;s Q-SAFE committee asks financial institutions to build.
            </p>
            {cbomUrl && (
              <a
                href={cbomUrl}
                download
                className="inline-flex shrink-0 items-center gap-2 rounded-md border border-border px-4 py-2 text-sm font-medium hover:bg-muted"
              >
                <Layers3 className="h-4 w-4" aria-hidden="true" />
                Download CBOM
              </a>
            )}
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Previous Reports</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {reports.map((report) => (
            <ReportRow key={report.id} report={report} />
          ))}
          {reports.length === 0 && <Empty text="No reports generated yet." />}
        </CardContent>
      </Card>
    </div>
  );
}

export function ReportRow({ report }: { report: Report }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-4 text-sm">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <p className="font-medium">{report.title}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {new Date(report.created_at).toLocaleString()} · {report.status} · Narrative: {report.narrative_generator}
          </p>
          <p className="mt-3 max-w-4xl leading-6 text-muted-foreground">{report.summary}</p>
        </div>
        <Button
          type="button"
          variant="secondary"
          onClick={() => window.open(`${apiBaseUrl}${report.download_url}`, "_blank", "noopener,noreferrer")}
        >
          Download Report
        </Button>
      </div>
    </div>
  );
}
