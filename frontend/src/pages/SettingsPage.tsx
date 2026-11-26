import { useMutation } from "@tanstack/react-query";
import { Download, ShieldX } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/input";
import { api, ApiError, downloadBlob } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useTheme, type Theme } from "@/lib/theme";
import type { Language } from "@/lib/types";
import { LANGUAGES } from "@/lib/utils";

export function SettingsPage() {
  const { user, setUser, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const updateLang = useMutation({
    mutationFn: (lang: Language) => api.updateMe({ preferred_language: lang }),
    onSuccess: setUser,
  });
  const exportData = useMutation({
    mutationFn: api.exportAccount,
    onSuccess: (blob) => downloadBlob(blob, "mediscan-export.json"),
  });
  const deleteAccount = useMutation({
    mutationFn: () => api.deleteAccount(password),
    onSuccess: () => void logout(),
  });
  const delErr = deleteAccount.error instanceof ApiError ? deleteAccount.error : null;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>
      <Card>
        <CardHeader>
          <CardTitle>Preferences</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Default explanation language" htmlFor="pref-lang">
            <Select id="pref-lang" value={user?.preferred_language ?? "en"} onChange={(e) => updateLang.mutate(e.target.value as Language)}>
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>{l.label}</option>
              ))}
            </Select>
          </Field>
          <Field label="Theme" htmlFor="pref-theme">
            <Select id="pref-theme" value={theme} onChange={(e) => setTheme(e.target.value as Theme)}>
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </Select>
          </Field>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Your data</CardTitle>
          <CardDescription>Download everything MediScan stores about you, or erase your account permanently.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="outline" onClick={() => exportData.mutate()} disabled={exportData.isPending}>
            <Download className="h-4 w-4" aria-hidden="true" /> Export all data (JSON)
          </Button>
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="danger">
                <ShieldX className="h-4 w-4" aria-hidden="true" /> Delete account
              </Button>
            </DialogTrigger>
            <DialogContent title="Delete your account?" description="All profiles, reports, files, explanations and share links are erased. This cannot be undone.">
              <form
                className="space-y-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  deleteAccount.mutate();
                }}
              >
                <Field label="Password" htmlFor="del-password" error={delErr?.fields?.password?.[0]}>
                  <Input id="del-password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
                </Field>
                <Field label='Type "DELETE" to confirm' htmlFor="del-confirm">
                  <Input id="del-confirm" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
                </Field>
                <Button type="submit" variant="danger" disabled={confirm !== "DELETE" || deleteAccount.isPending}>
                  Permanently delete
                </Button>
              </form>
            </DialogContent>
          </Dialog>
        </CardContent>
      </Card>
    </div>
  );
}
