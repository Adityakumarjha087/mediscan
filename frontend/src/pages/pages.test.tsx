import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { api, tokenStore } from "@/lib/api";
import { authedRoutes, demoUser, insightsFor, mockFetch, renderApp, sampleReport } from "@/test/utils";
import { LoginPage, RegisterPage } from "./AuthPages";
import { DashboardPage } from "./DashboardPage";
import { ReportPage } from "./ReportPage";
import { SharedReportPage } from "./SharedReportPage";
import { UploadPage } from "./UploadPage";

const profiles = [
  { id: 1, display_name: "Alex (demo)", relationship: "self", sex: "male", birth_year: 1986, report_count: 1, created_at: "" },
];
const anonymous = { "POST /api/auth/refresh/": () => ({ status: 401, body: {} }) };

describe("LoginPage", () => {
  it("explains when the email is not verified", async () => {
    mockFetch({
      ...anonymous,
      "/api/auth/providers/": { email: true, google: false, google_login_url: null },
      "POST /api/auth/login/": () => ({
        status: 403,
        body: { error: { code: "email_not_verified", message: "verify" } },
      }),
    });
    renderApp(<LoginPage />, { path: "/login", route: "/login" });
    await userEvent.type(await screen.findByLabelText("Email"), "a@b.co");
    await userEvent.type(screen.getByLabelText("Password"), "secret123");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/verify your email/i);
    expect(screen.getByTestId("disclaimer")).toBeInTheDocument();
  });

  it("signs in and redirects", async () => {
    const { calls } = mockFetch({
      ...anonymous,
      "/api/auth/providers/": { email: true, google: true, google_login_url: "/accounts/google/login/" },
      "POST /api/auth/login/": { access: "tok", user: demoUser },
    });
    renderApp(<LoginPage />, { path: "/login", route: "/login" });
    expect(await screen.findByRole("link", { name: /continue with google/i })).toHaveAttribute(
      "href",
      "/accounts/google/login/",
    );
    await userEvent.type(screen.getByLabelText("Email"), "demo@mediscan.dev");
    await userEvent.type(screen.getByLabelText("Password"), "pw");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("other page")).toBeInTheDocument();
    expect(tokenStore.get()).toBe("tok");
    expect(calls.some((c) => c.url === "/api/auth/login/")).toBe(true);
  });
});

describe("RegisterPage", () => {
  it("requires acknowledging the educational disclaimer and shows field errors", async () => {
    mockFetch({
      ...anonymous,
      "/api/auth/providers/": { email: true, google: false },
      "POST /api/auth/register/": () => ({
        status: 400,
        body: {
          error: {
            code: "invalid",
            message: "Validation failed.",
            fields: { email: ["An account with this email already exists."] },
          },
        },
      }),
    });
    renderApp(<RegisterPage />, { path: "/register", route: "/register" });
    await userEvent.type(await screen.findByLabelText("Email"), "a@b.co");
    await userEvent.type(screen.getByLabelText("Password"), "Sup3r-Secret-pass!");
    const submit = screen.getByRole("button", { name: "Create account" });
    expect(submit).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(submit);
    expect(await screen.findByText(/already exists/)).toBeInTheDocument();
  });
});

describe("DashboardPage", () => {
  it("lists reports for the selected profile with abnormal counts", async () => {
    mockFetch({
      ...authedRoutes,
      "/api/profiles/": profiles,
      "/api/reports/": { count: 1, next: null, previous: null, results: [sampleReport] },
    });
    renderApp(<DashboardPage />);
    expect(await screen.findByText(/1 outside range/)).toBeInTheDocument();
    expect(screen.getByTestId("stat-reports")).toHaveTextContent("1");
    expect(screen.getByText("Hello, Demo")).toBeInTheDocument();
  });

  it("shows an empty state without profiles", async () => {
    mockFetch({ ...authedRoutes, "/api/profiles/": [] });
    renderApp(<DashboardPage />);
    expect(await screen.findByText("No family profiles yet")).toBeInTheDocument();
  });
});

describe("ReportPage", () => {
  it("renders results, switches explanation language and lists doctor questions", async () => {
    const { calls } = mockFetch({
      ...authedRoutes,
      "/api/reports/r1/insights/": (url: string) => ({
        body: insightsFor(new URL(url, "http://x").searchParams.get("lang") ?? "en"),
      }),
      "/api/reports/r1/": sampleReport,
    });
    renderApp(<ReportPage />, { path: "/reports/:id", route: "/reports/r1" });
    expect(await screen.findByText("[en] Hemoglobin carries oxygen [1].")).toBeInTheDocument();
    expect(screen.getByTestId("doctor-questions")).toHaveTextContent("low hemoglobin");
    expect(screen.getByText("1 low")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Explanation language"), "hi");
    expect(await screen.findByText("[hi] Hemoglobin carries oxygen [1].")).toBeInTheDocument();
    expect(calls.some((c) => c.url.endsWith("lang=hi"))).toBe(true);
  });

  it("shows a retry action for failed reports", async () => {
    mockFetch({
      ...authedRoutes,
      "/api/reports/r1/": { ...sampleReport, status: "failed", error: "No lab values were recognised.", results: [] },
    });
    renderApp(<ReportPage />, { path: "/reports/:id", route: "/reports/r1" });
    expect(await screen.findByText("We couldn't read this report")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
  });

  it("shows not found for missing reports", async () => {
    mockFetch({ ...authedRoutes });
    renderApp(<ReportPage />, { path: "/reports/:id", route: "/reports/zzz" });
    expect(await screen.findByText("Report not found")).toBeInTheDocument();
  });
});

describe("UploadPage", () => {
  it("rejects unsupported files before uploading", async () => {
    mockFetch({ ...authedRoutes, "/api/profiles/": profiles });
    renderApp(<UploadPage />, { path: "/upload", route: "/upload" });
    const input = await screen.findByLabelText("Choose report file");
    await userEvent.upload(input, new File(["x"], "notes.txt", { type: "text/plain" }), { applyAccept: false });
    expect(screen.getByRole("alert")).toHaveTextContent(/PDF, PNG or JPEG/);
    expect(screen.getByRole("button", { name: /upload and analyse/i })).toBeDisabled();
  });

  it("uploads a PDF and navigates to the report", async () => {
    const { calls } = mockFetch({
      ...authedRoutes,
      "/api/profiles/": profiles,
      "POST /api/reports/": () => ({ status: 202, body: { ...sampleReport, status: "pending" } }),
    });
    renderApp(<UploadPage />, { path: "/upload", route: "/upload" });
    const input = await screen.findByLabelText("Choose report file");
    await userEvent.upload(input, new File(["%PDF-1.4"], "lab.pdf", { type: "application/pdf" }));
    await userEvent.click(screen.getByRole("button", { name: /upload and analyse/i }));
    expect(await screen.findByText("other page")).toBeInTheDocument();
    const upload = calls.find((c) => c.init?.method === "POST" && c.url === "/api/reports/");
    expect(upload?.init?.body).toBeInstanceOf(FormData);
  });
});

describe("SharedReportPage", () => {
  it("shows an error for expired links", async () => {
    mockFetch({ ...anonymous });
    renderApp(<SharedReportPage />, { path: "/share/:token", route: "/share/abc" });
    expect(await screen.findByText("Link unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("disclaimer")).toBeInTheDocument();
  });

  it("renders a shared report read-only", async () => {
    mockFetch({
      ...anonymous,
      "/api/public/shares/abc/": {
        report: sampleReport,
        profile: { display_name: "Alex (demo)", sex: "male", birth_year: 1986 },
        insights: insightsFor("en"),
        expires_at: "2026-12-01T00:00:00Z",
        disclaimer: "MediScan is an educational tool and does NOT provide medical advice.",
      },
    });
    renderApp(<SharedReportPage />, { path: "/share/:token", route: "/share/abc" });
    expect(await screen.findByTestId("result-hemoglobin")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete/i })).not.toBeInTheDocument();
  });
});

describe("api client", () => {
  it("refreshes the access token once on 401 and retries", async () => {
    tokenStore.set("expired");
    let meCalls = 0;
    mockFetch({
      "POST /api/auth/refresh/": { access: "fresh" },
      "/api/auth/me/": () => {
        meCalls += 1;
        return meCalls === 1 ? { status: 401, body: {} } : { body: demoUser };
      },
    });
    await expect(api.me()).resolves.toEqual(demoUser);
    expect(tokenStore.get()).toBe("fresh");
  });

  it("raises ApiError with field details", async () => {
    mockFetch({
      "POST /api/profiles/": () => ({
        status: 400,
        body: { error: { code: "invalid", message: "Validation failed.", fields: { display_name: ["Name is required."] } } },
      }),
    });
    await expect(api.createProfile({})).rejects.toMatchObject({ status: 400, detail: "Name is required." });
  });
});
