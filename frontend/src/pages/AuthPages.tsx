import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router-dom";
import { DisclaimerBanner } from "@/components/Disclaimer";
import { Logo } from "@/components/Layout";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, Spinner } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function AuthShell({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col">
      <DisclaimerBanner />
      <div className="flex items-center justify-between px-4 py-3">
        <Logo />
        <ThemeToggle />
      </div>
      <main id="main" className="flex flex-1 items-center justify-center px-4 py-8">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>
              <span className="text-2xl">{title}</span>
            </CardTitle>
            <CardDescription>{description}</CardDescription>
          </CardHeader>
          <CardContent>{children}</CardContent>
        </Card>
      </main>
    </div>
  );
}

function GoogleButton() {
  const { data } = useQuery({ queryKey: ["providers"], queryFn: api.providers, staleTime: Infinity });
  if (!data?.google || !data.google_login_url) return null;
  return (
    <>
      <div className="my-4 flex items-center gap-2 text-xs text-muted-foreground">
        <span className="h-px flex-1 bg-border" /> or <span className="h-px flex-1 bg-border" />
      </div>
      <Button asChild variant="outline" className="w-full">
        <a href={data.google_login_url}>Continue with Google</a>
      </Button>
    </>
  );
}

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "network", "Network error"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Welcome back" description="Sign in to understand your lab reports in plain language.">
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Field label="Email" htmlFor="email">
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password" htmlFor="password">
          <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error.code === "email_not_verified" ? "Please verify your email first — check your inbox." : error.detail}
          </p>
        )}
        <Button type="submit" className="w-full" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <GoogleButton />
      <p className="mt-4 text-sm text-muted-foreground">
        New here?{" "}
        <Link to="/register" className="text-primary underline-offset-2 hover:underline">
          Create an account
        </Link>
      </p>
      <p className="mt-2 rounded-lg bg-muted p-2 text-xs text-muted-foreground">
        Demo: <code>demo@mediscan.dev</code> / <code>MediScan-Demo-2026!</code> (synthetic data)
      </p>
    </AuthShell>
  );
}

export function RegisterPage() {
  const [form, setForm] = useState({ email: "", password: "", first_name: "" });
  const [accepted, setAccepted] = useState(false);
  const mutation = useMutation({
    mutationFn: () => api.register(form.email, form.password, form.first_name),
  });
  const err = mutation.error instanceof ApiError ? mutation.error : null;

  if (mutation.isSuccess) {
    return (
      <AuthShell title="Check your email" description={`We sent a verification link to ${form.email}.`}>
        <p className="text-sm text-muted-foreground">Open the link to activate your account, then sign in.</p>
        <Button asChild className="mt-4 w-full">
          <Link to="/login">Go to sign in</Link>
        </Button>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Create your account" description="Manage lab reports for you and your family.">
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate();
        }}
      >
        <Field label="First name" htmlFor="first_name">
          <Input id="first_name" autoComplete="given-name" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
        </Field>
        <Field label="Email" htmlFor="reg-email" error={err?.fields?.email?.[0]}>
          <Input id="reg-email" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </Field>
        <Field
          label="Password"
          htmlFor="reg-password"
          hint="At least 8 characters; avoid common passwords."
          error={err?.fields?.password?.[0] ?? err?.fields?.non_field_errors?.[0]}
        >
          <Input id="reg-password" type="password" autoComplete="new-password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </Field>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
          <span>I understand MediScan is educational and not a substitute for professional medical advice.</span>
        </label>
        {err && !err.fields && <p role="alert" className="text-sm text-danger">{err.detail}</p>}
        <Button type="submit" className="w-full" disabled={!accepted || mutation.isPending}>
          {mutation.isPending ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <GoogleButton />
      <p className="mt-4 text-sm text-muted-foreground">
        Already registered?{" "}
        <Link to="/login" className="text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </AuthShell>
  );
}

export function VerifyEmailPage() {
  const { key = "" } = useParams();
  const mutation = useMutation({ mutationFn: () => api.verifyEmail(key) });
  const started = useRef(false);
  useEffect(() => {
    if (!started.current) {
      started.current = true;
      mutation.mutate();
    }
  }, [mutation]);
  return (
    <AuthShell title="Verify email" description="Confirming your email address.">
      {mutation.isPending && <Spinner label="Verifying…" />}
      {mutation.isSuccess && (
        <>
          <p className="text-sm">Your email is verified.</p>
          <Button asChild className="mt-4 w-full">
            <Link to="/login">Sign in</Link>
          </Button>
        </>
      )}
      {mutation.isError && <ErrorState title="Verification failed" message="The link is invalid or has expired." />}
    </AuthShell>
  );
}

export function AuthCallbackPage() {
  const { completeSocialLogin } = useAuth();
  const navigate = useNavigate();
  const [access] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get("access"));
  const [failed, setFailed] = useState(!access);
  useEffect(() => {
    window.history.replaceState(null, "", window.location.pathname); // drop token from URL
    if (!access) return;
    completeSocialLogin(access)
      .then(() => navigate("/", { replace: true }))
      .catch(() => setFailed(true));
  }, [access, completeSocialLogin, navigate]);
  return (
    <AuthShell title="Signing you in" description="Completing Google sign-in.">
      {failed ? <ErrorState message="Sign-in could not be completed." action={<Link to="/login">Back to sign in</Link>} /> : <Spinner />}
    </AuthShell>
  );
}
