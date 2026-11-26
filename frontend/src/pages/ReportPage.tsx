import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Download, Link2, MessageCircleQuestion, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ResultsTable } from "@/components/ResultsTable";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { ErrorState, LoadingBlock, Spinner } from "@/components/ui/feedback";
import { Field, Input, Select } from "@/components/ui/input";
import { api, ApiError, downloadBlob } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Language } from "@/lib/types";
import { formatDate, LANGUAGES } from "@/lib/utils";

function ShareDialog({ reportId }: { reportId: string }) {
  const qc = useQueryClient();
  const [hours, setHours] = useState(72);
  const [label, setLabel] = useState("");
  const [copied, setCopied] = useState(false);
  const shares = useQuery({ queryKey: ["shares", reportId], queryFn: () => api.shares(reportId) });
  const create = useMutation({
    mutationFn: () => api.createShare(reportId, hours, label),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["shares", reportId] }),
  });
  const revoke = useMutation({
    mutationFn: (id: number) => api.revokeShare(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["shares", reportId] }),
  });
  const url = create.data?.path ? `${window.location.origin}${create.data.path}` : null;

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Link2 className="h-4 w-4" aria-hidden="true" /> Share with doctor
        </Button>
      </DialogTrigger>
      <DialogContent title="Share a read-only link" description="Anyone with the link can view this report until it expires. You can revoke it at any time.">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate();
          }}
        >
          <Field label="Label (optional)" htmlFor="share-label">
            <Input id="share-label" placeholder="e.g. Dr. Rao" value={label} onChange={(e) => setLabel(e.target.value)} />
          </Field>
          <Field label="Expires after" htmlFor="share-hours">
            <Select id="share-hours" value={hours} onChange={(e) => setHours(Number(e.target.value))}>
              <option value={1}>1 hour</option>
              <option value={24}>24 hours</option>
              <option value={72}>3 days</option>
              <option value={168}>7 days</option>
            </Select>
          </Field>
          <Button type="submit" disabled={create.isPending}>
            {create.isPending ? "Creating…" : "Create link"}
          </Button>
        </form>
        {url && (
          <div className="mt-4 space-y-2 rounded-lg bg-muted p-3">
            <p className="text-xs text-muted-foreground">Copy this link now — it is shown only once.</p>
            <div className="flex gap-2">
              <Input readOnly value={url} aria-label="Share link" data-testid="share-url" />
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label="Copy link"
                onClick={() => {
                  void navigator.clipboard?.writeText(url);
                  setCopied(true);
                }}
              >
                <Copy className="h-4 w-4" />
              </Button>
            </div>
            {copied && <p className="text-xs text-emerald-600" role="status">Copied</p>}
          </div>
        )}
        {shares.data && shares.data.length > 0 && (
          <div className="mt-4">
            <h3 className="text-sm font-semibold">Existing links</h3>
            <ul className="mt-2 space-y-2 text-sm">
              {shares.data.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-2 rounded-lg border border-border px-3 py-2">
                  <span>
                    {s.label || `${s.token_prefix}…`} · {s.is_active ? `expires ${formatDate(s.expires_at)}` : "inactive"} · {s.view_count} views
                  </span>
                  {s.is_active && (
                    <Button size="sm" variant="ghost" onClick={() => revoke.mutate(s.id)}>
                      Revoke
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function QuestionsCard({ questions, loading }: { questions?: string[]; loading?: boolean }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <MessageCircleQuestion className="h-5 w-5 text-primary" aria-hidden="true" /> Questions for your doctor
        </CardTitle>
        <CardDescription>Generated from results outside the reference range. They do not imply any diagnosis.</CardDescription>
      </CardHeader>
      <CardContent>
        {loading && <Spinner label="Preparing questions…" />}
        {questions && (
          <ol className="list-decimal space-y-2 pl-5 text-sm" data-testid="doctor-questions">
            {questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

export function ReportPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [lang, setLang] = useState<Language>(user?.preferred_language ?? "en");

  const report = useQuery({
    queryKey: ["report", id],
    queryFn: () => api.report(id),
    refetchInterval: (q) => (q.state.data && ["pending", "processing"].includes(q.state.data.status) ? 1500 : false),
  });
  const completed = report.data?.status === "completed";
  const insights = useQuery({
    queryKey: ["insights", id, lang],
    queryFn: () => api.insights(id, lang),
    enabled: completed,
  });
  const del = useMutation({
    mutationFn: () => api.deleteReport(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["reports"] });
      navigate("/");
    },
  });
  const reprocess = useMutation({
    mutationFn: () => api.reprocess(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["report", id] }),
  });
  const exportPdf = useMutation({
    mutationFn: () => api.exportPdf(id),
    onSuccess: (blob) => downloadBlob(blob, `mediscan-report-${report.data?.report_date ?? id}.pdf`),
  });

  if (report.isLoading) return <LoadingBlock label="Loading report…" />;
  if (report.isError) {
    const notFound = report.error instanceof ApiError && report.error.status === 404;
    return <ErrorState title={notFound ? "Report not found" : "Could not load report"} action={<Link to="/" className="text-sm text-primary underline">Back to dashboard</Link>} />;
  }
  const r = report.data!;
  const counts = { low: 0, high: 0, normal: 0 };
  r.results.forEach((t) => {
    if (t.flag in counts) counts[t.flag as keyof typeof counts] += 1;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">
            <Link to={`/?profile=${r.profile}`} className="hover:underline">{r.profile_name}</Link>
          </p>
          <h1 className="text-2xl font-bold">Report · {formatDate(r.report_date ?? r.created_at)}</h1>
          <p className="text-sm text-muted-foreground">{r.lab_name || r.original_filename}</p>
        </div>
        {completed && (
          <div className="flex flex-wrap gap-2">
            <ShareDialog reportId={id} />
            <Button variant="outline" onClick={() => exportPdf.mutate()} disabled={exportPdf.isPending}>
              <Download className="h-4 w-4" aria-hidden="true" /> {exportPdf.isPending ? "Preparing…" : "Export PDF"}
            </Button>
            <Button
              variant="ghost"
              aria-label="Delete report"
              onClick={() => {
                if (window.confirm("Delete this report permanently?")) del.mutate();
              }}
            >
              <Trash2 className="h-4 w-4" />
            </Button>
          </div>
        )}
      </div>

      {(r.status === "pending" || r.status === "processing") && (
        <Card>
          <CardContent className="pt-5">
            <Spinner label="Reading your report — extracting and checking each value…" />
          </CardContent>
        </Card>
      )}

      {r.status === "failed" && (
        <ErrorState
          title="We couldn't read this report"
          message={r.error}
          action={
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => reprocess.mutate()}>
                <RefreshCw className="h-4 w-4" aria-hidden="true" /> Try again
              </Button>
              <Button size="sm" variant="ghost" onClick={() => del.mutate()}>
                Delete
              </Button>
            </div>
          }
        />
      )}

      {completed && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2 text-sm" aria-label="Summary">
              <span className="rounded-full bg-rose-100 px-3 py-1 text-rose-800 dark:bg-rose-950 dark:text-rose-200">{counts.high} high</span>
              <span className="rounded-full bg-blue-100 px-3 py-1 text-blue-800 dark:bg-blue-950 dark:text-blue-200">{counts.low} low</span>
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">{counts.normal} normal</span>
            </div>
            <div className="flex items-center gap-2">
              <label htmlFor="lang" className="text-sm text-muted-foreground">Explanation language</label>
              <Select id="lang" className="w-auto" value={lang} onChange={(e) => setLang(e.target.value as Language)}>
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>{l.label}</option>
                ))}
              </Select>
            </div>
          </div>
          {insights.isError && <ErrorState message="Explanations could not be generated right now." />}
          <ResultsTable results={r.results} insights={insights.data} />
          <QuestionsCard questions={insights.data?.questions} loading={insights.isLoading} />
          <p className="text-xs text-muted-foreground">
            Extracted with {r.extraction_method} ({r.llm_provider}) in {r.processing_ms ?? "?"} ms. Always check values against your original report.
          </p>
        </>
      )}
    </div>
  );
}
