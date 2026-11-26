import { ChevronDown, ExternalLink } from "lucide-react";
import { Fragment, useState } from "react";
import type { Insights, TestResult } from "@/lib/types";
import { cn, displayValue, rangeText } from "@/lib/utils";
import { FlagBadge } from "./FlagBadge";

function Explanation({ result, insights }: { result: TestResult; insights?: Insights }) {
  const exp = insights?.explanations[String(result.id)];
  if (!insights) return <p className="text-sm text-muted-foreground">Loading explanation…</p>;
  if (!exp) return <p className="text-sm text-muted-foreground">No explanation available.</p>;
  return (
    <div className="space-y-3" lang={insights.language}>
      <p className="text-sm leading-relaxed">{exp.text}</p>
      {exp.citations.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sources</p>
          <ol className="mt-1 space-y-1 text-xs">
            {exp.citations.map((c) => (
              <li key={c.index}>
                [{c.index}]{" "}
                <a href={c.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline">
                  {c.title} <ExternalLink className="h-3 w-3" aria-hidden="true" />
                </a>{" "}
                <span className="text-muted-foreground">— {c.source}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

export function ResultsTable({ results, insights }: { results: TestResult[]; insights?: Insights }) {
  const [openId, setOpenId] = useState<number | null>(() => results.find((r) => r.flag === "low" || r.flag === "high")?.id ?? null);
  return (
    <div className="overflow-hidden rounded-xl border border-border">
      <table className="w-full text-sm">
        <caption className="sr-only">Lab results with reference ranges and flags</caption>
        <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th scope="col" className="px-4 py-3">Test</th>
            <th scope="col" className="px-4 py-3">Result</th>
            <th scope="col" className="hidden px-4 py-3 sm:table-cell">Reference</th>
            <th scope="col" className="px-4 py-3">Flag</th>
            <th scope="col" className="w-10 px-2 py-3"><span className="sr-only">Details</span></th>
          </tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const { value, unit } = displayValue(r);
            const open = openId === r.id;
            const converted = r.value_canonical !== null && r.unit && r.unit !== r.canonical_unit;
            return (
              <Fragment key={r.id}>
                <tr className={cn("border-t border-border", open && "bg-muted/40")} data-testid={`result-${r.biomarker_code ?? r.id}`}>
                  <th scope="row" className="px-4 py-3 text-left font-medium">
                    {r.display_name}
                    {r.raw_name.toLowerCase() !== r.display_name.toLowerCase() && (
                      <span className="block text-xs font-normal text-muted-foreground">as “{r.raw_name}”</span>
                    )}
                  </th>
                  <td className="px-4 py-3 tabular-nums">
                    {value} <span className="text-muted-foreground">{unit}</span>
                    {converted && (
                      <span className="block text-xs text-muted-foreground">
                        reported {r.value} {r.unit}
                      </span>
                    )}
                  </td>
                  <td className="hidden px-4 py-3 tabular-nums text-muted-foreground sm:table-cell">
                    {rangeText(r.ref_low, r.ref_high, r.canonical_unit || r.unit)}
                    {r.range_source === "reference_db" && <span className="block text-xs">typical range*</span>}
                  </td>
                  <td className="px-4 py-3">
                    <FlagBadge flag={r.flag} critical={r.is_critical} />
                  </td>
                  <td className="px-2 py-3">
                    <button
                      type="button"
                      className="rounded-md p-1 hover:bg-muted"
                      aria-expanded={open}
                      aria-controls={`exp-${r.id}`}
                      aria-label={`${open ? "Hide" : "Show"} explanation for ${r.display_name}`}
                      onClick={() => setOpenId(open ? null : r.id)}
                    >
                      <ChevronDown className={cn("h-4 w-4 transition-transform", open && "rotate-180")} />
                    </button>
                  </td>
                </tr>
                {open && (
                  <tr id={`exp-${r.id}`} className="bg-muted/40">
                    <td colSpan={5} className="px-4 pb-4">
                      <Explanation result={r} insights={insights} />
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      {results.some((r) => r.range_source === "reference_db") && (
        <p className="border-t border-border px-4 py-2 text-xs text-muted-foreground">
          * No range was printed on the report, so a typical adult range from MediScan's curated dataset is shown.
        </p>
      )}
    </div>
  );
}
