import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { DisclaimerBanner } from "@/components/Disclaimer";
import { Logo } from "@/components/Layout";
import { ResultsTable } from "@/components/ResultsTable";
import { ThemeToggle } from "@/components/ThemeToggle";
import { ErrorState, LoadingBlock } from "@/components/ui/feedback";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { QuestionsCard } from "./ReportPage";

export function SharedReportPage() {
  const { token = "" } = useParams();
  const shared = useQuery({ queryKey: ["shared", token], queryFn: () => api.publicShare(token), retry: false });
  return (
    <div className="min-h-screen">
      <DisclaimerBanner text={shared.data?.disclaimer} />
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <Logo />
        <ThemeToggle />
      </header>
      <main id="main" className="mx-auto max-w-5xl space-y-6 px-4 py-6">
        {shared.isLoading && <LoadingBlock label="Loading shared report…" />}
        {shared.isError && <ErrorState title="Link unavailable" message="This link is invalid, has expired or was revoked by its owner." />}
        {shared.data && (
          <>
            <div>
              <p className="text-sm text-muted-foreground">Read-only report shared via MediScan · link expires {formatDate(shared.data.expires_at)}</p>
              <h1 className="text-2xl font-bold">
                {shared.data.profile.display_name} · {formatDate(shared.data.report.report_date ?? shared.data.report.created_at)}
              </h1>
              <p className="text-sm text-muted-foreground">
                {shared.data.report.lab_name}
                {shared.data.profile.birth_year ? ` · born ${shared.data.profile.birth_year}` : ""} · sex: {shared.data.profile.sex}
              </p>
            </div>
            <ResultsTable results={shared.data.report.results} insights={shared.data.insights} />
            <QuestionsCard questions={shared.data.insights.questions} />
          </>
        )}
      </main>
    </div>
  );
}
