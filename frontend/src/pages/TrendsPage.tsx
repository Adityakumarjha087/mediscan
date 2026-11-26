import { useQuery } from "@tanstack/react-query";
import { TrendingDown, TrendingUp } from "lucide-react";
import { useState } from "react";
import { FlagBadge } from "@/components/FlagBadge";
import { ProfilePicker } from "@/components/ProfilePicker";
import { TrendChart } from "@/components/TrendChart";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/feedback";
import { Select } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useSelectedProfile } from "@/lib/hooks";
import { formatNumber, rangeText } from "@/lib/utils";

export function TrendsPage() {
  const { profiles, selected, select, isLoading } = useSelectedProfile();
  const [category, setCategory] = useState("all");
  const trends = useQuery({
    queryKey: ["trends", selected?.id],
    queryFn: () => api.trends(selected!.id),
    enabled: !!selected,
  });
  if (isLoading) return <LoadingBlock />;
  if (!profiles?.length || !selected) return <EmptyState title="No profiles yet" />;

  const series = trends.data?.biomarkers ?? [];
  const categories = Array.from(new Set(series.map((s) => s.category))).sort();
  const visible = series.filter((s) => category === "all" || s.category === category);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Trends</h1>
          <p className="text-sm text-muted-foreground">Each biomarker across reports, in consistent units. Shaded band = reference range.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ProfilePicker profiles={profiles} value={selected.id} onChange={select} />
          <Select aria-label="Category" className="w-auto" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="all">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
        </div>
      </div>
      {trends.isLoading && <LoadingBlock label="Loading trends…" />}
      {trends.isError && <ErrorState message="Could not load trends." />}
      {trends.isSuccess && visible.length === 0 && (
        <EmptyState title="No trend data yet" message="Upload reports to see how values change over time." />
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {visible.map((s) => {
          const latest = s.points[s.points.length - 1]!;
          return (
            <Card key={s.code} data-testid={`trend-${s.code}`}>
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle>{s.name}</CardTitle>
                    <p className="text-xs text-muted-foreground">
                      {s.category} · range {rangeText(s.ref_low, s.ref_high, s.unit)}
                    </p>
                  </div>
                  <FlagBadge flag={s.latest_flag} />
                </div>
                <p className="text-sm">
                  Latest <strong>{formatNumber(latest.value)} {s.unit}</strong>
                  {s.change_pct !== null && (
                    <span className="ml-2 inline-flex items-center gap-1 text-muted-foreground">
                      {s.change_pct >= 0 ? <TrendingUp className="h-4 w-4" aria-hidden="true" /> : <TrendingDown className="h-4 w-4" aria-hidden="true" />}
                      {s.change_pct > 0 ? "+" : ""}
                      {s.change_pct}% since first report
                    </span>
                  )}
                </p>
              </CardHeader>
              <CardContent>
                <TrendChart series={s} />
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
