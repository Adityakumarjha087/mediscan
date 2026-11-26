import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2, UserPlus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, LoadingBlock } from "@/components/ui/feedback";
import { Field, Input, Select } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useProfiles } from "@/lib/hooks";
import type { Profile } from "@/lib/types";

const EMPTY = { display_name: "", relationship: "child" as Profile["relationship"], sex: "unspecified" as Profile["sex"], birth_year: "" };

export function ProfilesPage() {
  const qc = useQueryClient();
  const profiles = useProfiles();
  const [form, setForm] = useState(EMPTY);
  const create = useMutation({
    mutationFn: () =>
      api.createProfile({
        display_name: form.display_name,
        relationship: form.relationship,
        sex: form.sex,
        birth_year: form.birth_year ? Number(form.birth_year) : null,
      }),
    onSuccess: () => {
      setForm(EMPTY);
      void qc.invalidateQueries({ queryKey: ["profiles"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteProfile(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["profiles"] }),
  });
  const err = create.error instanceof ApiError ? create.error : null;

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <section aria-labelledby="family-heading" className="space-y-4">
        <h1 id="family-heading" className="text-2xl font-bold">Family profiles</h1>
        <p className="text-sm text-muted-foreground">One account can keep reports for several people. Names are encrypted at rest.</p>
        {profiles.isLoading && <LoadingBlock />}
        {profiles.isError && <ErrorState message="Could not load profiles." />}
        <ul className="grid gap-3 sm:grid-cols-2">
          {profiles.data?.map((p) => (
            <li key={p.id}>
              <Card>
                <CardContent className="flex items-start justify-between gap-2 pt-5">
                  <div>
                    <p className="font-semibold">{p.display_name}</p>
                    <p className="text-xs capitalize text-muted-foreground">
                      {p.relationship} · {p.sex}{p.birth_year ? ` · born ${p.birth_year}` : ""}
                    </p>
                    <Link to={`/?profile=${p.id}`} className="mt-2 inline-block text-sm text-primary hover:underline">
                      {p.report_count} report{p.report_count === 1 ? "" : "s"}
                    </Link>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Delete ${p.display_name}`}
                    onClick={() => {
                      if (window.confirm(`Delete ${p.display_name} and all their reports?`)) remove.mutate(p.id);
                    }}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      </section>
      <Card className="h-fit">
        <CardHeader>
          <CardTitle>Add a family member</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate();
            }}
          >
            <Field label="Name" htmlFor="p-name" error={err?.fields?.display_name?.[0]}>
              <Input id="p-name" required value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
            </Field>
            <Field label="Relationship" htmlFor="p-rel">
              <Select id="p-rel" value={form.relationship} onChange={(e) => setForm({ ...form, relationship: e.target.value as Profile["relationship"] })}>
                {["self", "partner", "child", "parent", "other"].map((r) => (
                  <option key={r} value={r}>{r[0]!.toUpperCase() + r.slice(1)}</option>
                ))}
              </Select>
            </Field>
            <Field label="Sex (used for sex-specific reference ranges)" htmlFor="p-sex">
              <Select id="p-sex" value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value as Profile["sex"] })}>
                <option value="unspecified">Prefer not to say</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
              </Select>
            </Field>
            <Field label="Birth year (optional)" htmlFor="p-year" error={err?.fields?.birth_year?.[0]}>
              <Input id="p-year" inputMode="numeric" value={form.birth_year} onChange={(e) => setForm({ ...form, birth_year: e.target.value })} />
            </Field>
            <Button type="submit" className="w-full" disabled={create.isPending}>
              <UserPlus className="h-4 w-4" aria-hidden="true" /> Add profile
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
