import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { Flag, TestResult } from "./types";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function formatNumber(value: number): string {
  return Number.isInteger(value) ? String(value) : String(Number(value.toFixed(2)));
}

export function rangeText(low: number | null, high: number | null, unit = ""): string {
  const u = unit ? ` ${unit}` : "";
  if (low !== null && high !== null) return `${formatNumber(low)}–${formatNumber(high)}${u}`;
  if (high !== null) return `< ${formatNumber(high)}${u}`;
  if (low !== null) return `> ${formatNumber(low)}${u}`;
  return "—";
}

export function displayValue(result: TestResult): { value: string; unit: string } {
  if (result.value_canonical !== null && result.canonical_unit) {
    return { value: formatNumber(result.value_canonical), unit: result.canonical_unit };
  }
  return { value: result.value, unit: result.unit };
}

export const FLAG_LABEL: Record<Flag, string> = {
  low: "Low",
  normal: "Normal",
  high: "High",
  unknown: "No range",
};

export const FLAG_STYLES: Record<Flag, string> = {
  low: "bg-blue-100 text-blue-800 ring-blue-300 dark:bg-blue-950 dark:text-blue-200 dark:ring-blue-800",
  normal:
    "bg-emerald-100 text-emerald-800 ring-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:ring-emerald-800",
  high: "bg-rose-100 text-rose-800 ring-rose-300 dark:bg-rose-950 dark:text-rose-200 dark:ring-rose-800",
  unknown: "bg-slate-100 text-slate-700 ring-slate-300 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-600",
};

export const FLAG_COLOR: Record<Flag, string> = {
  low: "#2563eb",
  normal: "#059669",
  high: "#e11d48",
  unknown: "#64748b",
};

export const LANGUAGES: { code: "en" | "hi" | "es"; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी (Hindi)" },
  { code: "es", label: "Español (Spanish)" },
];
