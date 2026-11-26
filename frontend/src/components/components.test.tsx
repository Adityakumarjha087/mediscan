import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ThemeProvider } from "@/lib/theme";
import type { Insights } from "@/lib/types";
import { insightsFor, sampleReport } from "@/test/utils";
import { DisclaimerBanner } from "./Disclaimer";
import { FlagBadge } from "./FlagBadge";
import { ResultsTable } from "./ResultsTable";
import { ThemeToggle } from "./ThemeToggle";
import { TrendChart } from "./TrendChart";

describe("FlagBadge", () => {
  it.each([
    ["low", "Low"],
    ["high", "High"],
    ["normal", "Normal"],
    ["unknown", "No range"],
  ] as const)("renders %s", (flag, label) => {
    render(<FlagBadge flag={flag} />);
    expect(screen.getByText(label)).toHaveAttribute("data-flag", flag);
  });

  it("announces critical values to screen readers", () => {
    render(<FlagBadge flag="high" critical />);
    expect(screen.getByText("(far outside the range)")).toHaveClass("sr-only");
  });
});

describe("DisclaimerBanner", () => {
  it("always says not medical advice", () => {
    render(<DisclaimerBanner />);
    const note = screen.getByRole("note", { name: /medical disclaimer/i });
    expect(note).toHaveTextContent(/not medical advice/i);
    expect(note).toHaveTextContent(/qualified healthcare professional/i);
  });
});

describe("ResultsTable", () => {
  it("shows values, normalised units, ranges and colour-coded flags", () => {
    render(<ResultsTable results={sampleReport.results} insights={insightsFor("en") as Insights} />);
    const hb = screen.getByTestId("result-hemoglobin");
    expect(hb).toHaveTextContent("Hemoglobin");
    expect(hb).toHaveTextContent("as “Hb”");
    expect(hb).toHaveTextContent("12–15.5 g/dL");
    expect(hb.querySelector("[data-flag='low']")).not.toBeNull();
    const glucose = screen.getByTestId("result-glucose_fasting");
    expect(glucose).toHaveTextContent("90.08 mg/dL");
    expect(glucose).toHaveTextContent("reported 5.0 mmol/L");
    expect(screen.getByText(/typical adult range/i)).toBeInTheDocument();
  });

  it("opens the first abnormal explanation with cited sources and toggles others", async () => {
    render(<ResultsTable results={sampleReport.results} insights={insightsFor("en") as Insights} />);
    expect(screen.getByText("[en] Hemoglobin carries oxygen [1].")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /what is hemoglobin/i });
    expect(link).toHaveAttribute("href", "https://medlineplus.gov/lab-tests/hemoglobin-test/");
    await userEvent.click(screen.getByRole("button", { name: /show explanation for fasting glucose/i }));
    expect(screen.getByText("[en] Glucose is sugar [1].")).toBeInTheDocument();
    expect(screen.queryByText("[en] Hemoglobin carries oxygen [1].")).not.toBeInTheDocument();
  });

  it("shows a loading hint before insights arrive", () => {
    render(<ResultsTable results={sampleReport.results} />);
    expect(screen.getByText(/loading explanation/i)).toBeInTheDocument();
  });
});

describe("ThemeToggle", () => {
  it("cycles light → dark → system and updates the html class", async () => {
    localStorage.setItem("mediscan-theme", "light");
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    const button = screen.getByRole("button", { name: /light theme/i });
    expect(document.documentElement).not.toHaveClass("dark");
    await userEvent.click(button);
    expect(document.documentElement).toHaveClass("dark");
    expect(localStorage.getItem("mediscan-theme")).toBe("dark");
    await userEvent.click(screen.getByRole("button", { name: /dark theme/i }));
    expect(localStorage.getItem("mediscan-theme")).toBeNull();
    expect(screen.getByRole("button", { name: /system theme/i })).toBeInTheDocument();
  });
});

describe("TrendChart", () => {
  it("provides an accessible text summary of the series", () => {
    render(
      <TrendChart
        series={{
          code: "ldl",
          name: "LDL Cholesterol",
          category: "Lipid panel",
          unit: "mg/dL",
          ref_low: null,
          ref_high: 99,
          latest_flag: "high",
          change_pct: -21.1,
          points: [
            { date: "2026-01-15", value: 142, flag: "high", report_id: "a" },
            { date: "2026-09-18", value: 112, flag: "high", report_id: "b" },
          ],
        }}
      />,
    );
    expect(screen.getByText(/LDL Cholesterol over time/)).toHaveTextContent("142 mg/dL (high)");
  });
});
