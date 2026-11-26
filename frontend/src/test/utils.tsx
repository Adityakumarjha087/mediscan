import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/lib/auth";
import { ThemeProvider } from "@/lib/theme";
import type { ReportDetail, User } from "@/lib/types";

type Handler = (url: string, init?: RequestInit) => { status?: number; body?: unknown } | undefined;

export function mockFetch(routes: Record<string, unknown | Handler>) {
  const calls: { url: string; init?: RequestInit }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method ?? "GET").toUpperCase();
    calls.push({ url, init });
    const key = Object.keys(routes)
      .filter((k) => {
        const [m, p] = k.includes(" ") ? k.split(" ") : ["GET", k];
        return m === method && url.startsWith(p!);
      })
      .sort((a, b) => b.length - a.length)[0];
    let status = 404;
    let body: unknown = { error: { code: "not_found", message: "Not found" } };
    if (key) {
      const route = routes[key];
      if (typeof route === "function") {
        const res = (route as Handler)(url, init) ?? {};
        status = res.status ?? 200;
        body = res.body;
      } else {
        status = 200;
        body = route;
      }
    }
    return new Response(status === 204 ? null : JSON.stringify(body ?? {}), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return { fn, calls };
}

export const demoUser: User = {
  id: 1,
  email: "demo@mediscan.dev",
  first_name: "Demo",
  last_name: "",
  role: "member",
  preferred_language: "en",
  email_verified: true,
  date_joined: "2026-01-01T00:00:00Z",
};

export const authedRoutes = {
  "POST /api/auth/refresh/": { access: "token-1" },
  "/api/auth/me/": demoUser,
};

export function renderApp(ui: ReactElement, { path = "/", route = "/" }: { path?: string; route?: string } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <ThemeProvider>
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[route]}>
          <AuthProvider>
            <Routes>
              <Route path={path} element={ui} />
              <Route path="*" element={<div>other page</div>} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    </ThemeProvider>,
  );
}

export const sampleReport: ReportDetail = {
  id: "r1",
  profile: 1,
  profile_name: "Alex (demo)",
  original_filename: "lab.pdf",
  content_type: "application/pdf",
  status: "completed",
  error: "",
  report_date: "2026-01-15",
  lab_name: "Synthetic Diagnostics Laboratory",
  extraction_method: "pdf-text+rule-based",
  llm_provider: "fake",
  processing_ms: 25,
  result_count: 2,
  abnormal_count: 1,
  created_at: "2026-01-15T10:00:00Z",
  disclaimer: "Not medical advice",
  results: [
    {
      id: 11,
      biomarker_code: "hemoglobin",
      category: "Complete blood count",
      raw_name: "Hb",
      display_name: "Hemoglobin",
      value: "11.2",
      unit: "g/dL",
      value_canonical: 11.2,
      canonical_unit: "g/dL",
      ref_low: 12,
      ref_high: 15.5,
      ref_text: "12.0 - 15.5",
      range_source: "report",
      flag: "low",
      is_critical: false,
    },
    {
      id: 12,
      biomarker_code: "glucose_fasting",
      category: "Metabolic",
      raw_name: "FBS",
      display_name: "Fasting Glucose",
      value: "5.0",
      unit: "mmol/L",
      value_canonical: 90.08,
      canonical_unit: "mg/dL",
      ref_low: 70,
      ref_high: 99,
      ref_text: "",
      range_source: "reference_db",
      flag: "normal",
      is_critical: false,
    },
  ],
};

export function insightsFor(lang: string) {
  return {
    language: lang,
    provider: "fake",
    questions: [`[${lang}] What could be contributing to my low hemoglobin?`],
    explanations: {
      "11": {
        text: `[${lang}] Hemoglobin carries oxygen [1].`,
        provider: "fake",
        citations: [{ index: 1, title: "What is Hemoglobin?", source: "MedlinePlus", url: "https://medlineplus.gov/lab-tests/hemoglobin-test/", snippet: "" }],
      },
      "12": { text: `[${lang}] Glucose is sugar [1].`, provider: "fake", citations: [] },
    },
  };
}
