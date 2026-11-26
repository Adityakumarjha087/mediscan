import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { LoadingBlock } from "@/components/ui/feedback";
import { useAuth } from "@/lib/auth";
import { AuthCallbackPage, LoginPage, RegisterPage, VerifyEmailPage } from "@/pages/AuthPages";
import { DashboardPage } from "@/pages/DashboardPage";
import { ProfilesPage } from "@/pages/ProfilesPage";
import { ReportPage } from "@/pages/ReportPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SharedReportPage } from "@/pages/SharedReportPage";
import { UploadPage } from "@/pages/UploadPage";

// Recharts is heavy: load the trends page on demand.
const TrendsPage = lazy(() => import("@/pages/TrendsPage").then((m) => ({ default: m.TrendsPage })));

function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return (
      <div className="mx-auto max-w-md p-8">
        <LoadingBlock label="Restoring your session…" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

function NotFound() {
  return (
    <div className="py-16 text-center">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <a href="/" className="mt-4 inline-block text-primary underline">Go home</a>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email/:key" element={<VerifyEmailPage />} />
      <Route path="/auth/callback" element={<AuthCallbackPage />} />
      <Route path="/share/:token" element={<SharedReportPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/reports/:id" element={<ReportPage />} />
          <Route
            path="/trends"
            element={
              <Suspense fallback={<LoadingBlock label="Loading charts…" />}>
                <TrendsPage />
              </Suspense>
            }
          />
          <Route path="/profiles" element={<ProfilesPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
