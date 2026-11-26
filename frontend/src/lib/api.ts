import type {
  Insights,
  Language,
  Paginated,
  Profile,
  ReportDetail,
  ReportSummary,
  SharedReport,
  ShareLink,
  TrendSeries,
  User,
} from "./types";

export class ApiError extends Error {
  status: number;
  code: string;
  fields?: Record<string, string[]>;
  data?: unknown;

  constructor(status: number, code: string, message: string, fields?: Record<string, string[]>, data?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.data = data;
  }

  /** First human-readable message, preferring field errors. */
  get detail(): string {
    if (this.fields) {
      const first = Object.values(this.fields).flat()[0];
      if (first) return String(first);
    }
    return this.message;
  }
}

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onAuthLost: (() => void) | null = null;

export const tokenStore = {
  get: () => accessToken,
  set: (token: string | null) => {
    accessToken = token;
  },
  onAuthLost: (cb: (() => void) | null) => {
    onAuthLost = cb;
  },
};

async function parseError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* non-JSON error */
  }
  const err = (body as { error?: { code?: string; message?: string; fields?: Record<string, string[]> } })?.error;
  return new ApiError(
    res.status,
    err?.code ?? "http_error",
    err?.message ?? `Request failed (${res.status})`,
    err?.fields,
    err,
  );
}

export async function refreshAccess(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const res = await fetch("/api/auth/refresh/", {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (!res.ok) return false;
        const data = (await res.json()) as { access: string };
        tokenStore.set(data.access);
        return true;
      } catch {
        return false;
      } finally {
        setTimeout(() => {
          refreshing = null;
        }, 0);
      }
    })();
  }
  return refreshing;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
  raw?: boolean;
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, auth = true, raw = false } = opts;
  const doFetch = () => {
    const headers: Record<string, string> = { Accept: "application/json" };
    let payload: BodyInit | undefined;
    if (body instanceof FormData) {
      payload = body;
    } else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
    if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
    return fetch(path, { method, headers, body: payload, credentials: "include" });
  };

  let res = await doFetch();
  if (res.status === 401 && auth) {
    if (await refreshAccess()) {
      res = await doFetch();
    } else {
      tokenStore.set(null);
      onAuthLost?.();
    }
  }
  if (!res.ok) throw await parseError(res);
  if (raw) return (await res.blob()) as T;
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  // auth
  login: (email: string, password: string) =>
    request<{ access: string; user: User }>("/api/auth/login/", {
      method: "POST",
      body: { email, password },
      auth: false,
    }),
  register: (email: string, password: string, first_name: string) =>
    request<{ detail: string }>("/api/auth/register/", {
      method: "POST",
      body: { email, password, first_name },
      auth: false,
    }),
  verifyEmail: (key: string) =>
    request<{ detail: string }>("/api/auth/verify-email/", { method: "POST", body: { key }, auth: false }),
  resendVerification: (email: string) =>
    request<{ detail: string }>("/api/auth/resend-verification/", {
      method: "POST",
      body: { email },
      auth: false,
    }),
  logout: () => request<void>("/api/auth/logout/", { method: "POST", body: {}, auth: false }),
  me: () => request<User>("/api/auth/me/"),
  updateMe: (patch: Partial<Pick<User, "first_name" | "last_name" | "preferred_language">>) =>
    request<User>("/api/auth/me/", { method: "PATCH", body: patch }),
  providers: () =>
    request<{ email: boolean; google: boolean; google_login_url: string | null }>("/api/auth/providers/", {
      auth: false,
    }),

  // profiles
  profiles: () => request<Profile[]>("/api/profiles/"),
  createProfile: (data: Partial<Profile>) => request<Profile>("/api/profiles/", { method: "POST", body: data }),
  updateProfile: (id: number, data: Partial<Profile>) =>
    request<Profile>(`/api/profiles/${id}/`, { method: "PATCH", body: data }),
  deleteProfile: (id: number) => request<void>(`/api/profiles/${id}/`, { method: "DELETE" }),
  trends: (id: number) => request<{ profile_id: number; biomarkers: TrendSeries[] }>(`/api/profiles/${id}/trends/`),

  // reports
  reports: (profile?: number) =>
    request<Paginated<ReportSummary>>(`/api/reports/?page_size=100${profile ? `&profile=${profile}` : ""}`),
  report: (id: string) => request<ReportDetail>(`/api/reports/${id}/`),
  upload: (file: File, profile: number, reportDate?: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("profile", String(profile));
    if (reportDate) form.append("report_date", reportDate);
    return request<ReportSummary>("/api/reports/", { method: "POST", body: form });
  },
  deleteReport: (id: string) => request<void>(`/api/reports/${id}/`, { method: "DELETE" }),
  reprocess: (id: string) => request<ReportSummary>(`/api/reports/${id}/reprocess/`, { method: "POST" }),
  insights: (id: string, lang: Language) => request<Insights>(`/api/reports/${id}/insights/?lang=${lang}`),
  exportPdf: (id: string) => request<Blob>(`/api/reports/${id}/export/`, { raw: true }),

  // sharing
  shares: (id: string) => request<ShareLink[]>(`/api/reports/${id}/shares/`),
  createShare: (id: string, expires_in_hours: number, label: string) =>
    request<ShareLink>(`/api/reports/${id}/shares/`, { method: "POST", body: { expires_in_hours, label } }),
  revokeShare: (shareId: number) => request<void>(`/api/shares/${shareId}/`, { method: "DELETE" }),
  publicShare: (token: string) =>
    request<SharedReport>(`/api/public/shares/${encodeURIComponent(token)}/`, { auth: false }),

  // privacy
  exportAccount: () => request<Blob>("/api/account/", { raw: true }),
  deleteAccount: (password: string) =>
    request<void>("/api/account/", { method: "DELETE", body: { password, confirm: "DELETE" } }),
};

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
