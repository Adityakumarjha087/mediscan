import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileText, FileUp, Loader2, XCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { ProfilePicker } from "@/components/ProfilePicker";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/feedback";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSelectedProfile } from "@/lib/hooks";
import type { ReportSummary } from "@/lib/types";
import { formatDate } from "@/lib/utils";

function StatusIcon({ status }: { status: ReportSummary["status"] }) {
  if (status === "completed") return <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-label="Completed" />;
  if (status === "failed") return <XCircle className="h-5 w-5 text-danger" aria-label="Failed" />;
  return <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" aria-label="Processing" />;
}

export function DashboardPage() {
  const { user } = useAuth();
  const { profiles, selected, select, isLoading, error } = useSelectedProfile();
  const reports = useQuery({
    queryKey: ["reports", selected?.id],
    queryFn: () => api.reports(selected?.id),
    enabled: !!selected,
    refetchInterval: (q) =>
      q.state.data?.results.some((r) => r.status === "pending" || r.status === "processing") ? 2000 : false,
  });

  if (isLoading) return <LoadingBlock label="Loading your family profiles…" />;
  if (error) return <ErrorState message="Could not load profiles." />;
  if (!profiles?.length) {
    return (
      <EmptyState
        title="No family profiles yet"
        message="Create a profile for yourself or a family member to start uploading lab reports."
        action={<Button asChild><Link to="/profiles">Add a profile</Link></Button>}
      />
    );
  }

  const list = reports.data?.results ?? [];
  const abnormal = list.reduce((n, r) => n + r.abnormal_count, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Hello{user?.first_name ? `, ${user.first_name}` : ""}</h1>
          <p className="text-sm text-muted-foreground">Your lab reports, explained in plain language.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ProfilePicker profiles={profiles} value={selected?.id} onChange={select} />
          <Button asChild>
            <Link to={`/upload?profile=${selected?.id ?? ""}`}>
              <FileUp className="h-4 w-4" aria-hidden="true" /> Upload report
            </Link>
          </Button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardContent className="pt-5">
            <p className="text-sm text-muted-foreground">Reports</p>
            <p className="text-3xl font-bold" data-testid="stat-reports">{list.length}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-5">
            <p className="text-sm text-muted-foreground">Values outside range</p>
            <p className="text-3xl font-bold">{abnormal}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-5">
            <p className="text-sm text-muted-foreground">Latest report</p>
            <p className="text-xl font-semibold">{formatDate(list[0]?.report_date ?? list[0]?.created_at)}</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Reports for {selected?.display_name}</CardTitle>
        </CardHeader>
        <CardContent>
          {reports.isLoading && <LoadingBlock />}
          {reports.isError && <ErrorState message="Could not load reports." />}
          {reports.isSuccess && list.length === 0 && (
            <EmptyState
              icon={<FileText className="h-8 w-8" />}
              title="No reports yet"
              message="Upload a blood-test PDF or photo to see each value explained."
              action={<Button asChild><Link to={`/upload?profile=${selected?.id}`}>Upload your first report</Link></Button>}
            />
          )}
          {list.length > 0 && (
            <ul className="divide-y divide-border" aria-label="Reports">
              {list.map((r) => (
                <li key={r.id}>
                  <Link to={`/reports/${r.id}`} className="flex items-center gap-3 rounded-lg px-2 py-3 hover:bg-muted">
                    <StatusIcon status={r.status} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{formatDate(r.report_date ?? r.created_at)} · {r.lab_name || r.original_filename}</p>
                      <p className="text-xs text-muted-foreground">
                        {r.status === "completed" ? `${r.result_count} tests` : r.status === "failed" ? r.error : "Processing…"}
                      </p>
                    </div>
                    {r.abnormal_count > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-800 dark:bg-rose-950 dark:text-rose-200">
                        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" /> {r.abnormal_count} outside range
                      </span>
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
