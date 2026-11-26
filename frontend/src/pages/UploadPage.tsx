import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileUp, UploadCloud } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ProfilePicker } from "@/components/ProfilePicker";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useSelectedProfile } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const ACCEPT = ["application/pdf", "image/png", "image/jpeg"];
const MAX_MB = 10;

export function UploadPage() {
  const { profiles, selected, select, isLoading } = useSelectedProfile();
  const [file, setFile] = useState<File | null>(null);
  const [date, setDate] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const qc = useQueryClient();

  const mutation = useMutation({
    mutationFn: () => api.upload(file as File, selected!.id, date || undefined),
    onSuccess: (report) => {
      void qc.invalidateQueries({ queryKey: ["reports"] });
      navigate(`/reports/${report.id}`);
    },
  });

  const choose = (f: File | undefined) => {
    setLocalError(null);
    if (!f) return;
    if (!ACCEPT.includes(f.type)) return setLocalError("Please choose a PDF, PNG or JPEG file.");
    if (f.size > MAX_MB * 1024 * 1024) return setLocalError(`Files must be smaller than ${MAX_MB} MB.`);
    setFile(f);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    choose(e.dataTransfer.files[0]);
  };

  if (isLoading) return <LoadingBlock />;
  if (!profiles?.length) {
    return <EmptyState title="Create a profile first" action={<Button asChild><Link to="/profiles">Add a profile</Link></Button>} />;
  }

  const apiErr = mutation.error instanceof ApiError ? mutation.error : null;
  const duplicateId = apiErr?.code === "duplicate" ? (apiErr.data as { report_id?: string })?.report_id : undefined;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Upload a lab report</h1>
        <p className="text-sm text-muted-foreground">
          PDF (with selectable text) works best. Photos and scans are read with OCR. Files are encrypted at rest.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Report file</CardTitle>
          <CardDescription>We extract each test name, value, unit and reference range.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <ProfilePicker profiles={profiles} value={selected?.id} onChange={select} id="upload-profile" />
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            className={cn(
              "flex flex-col items-center gap-3 rounded-xl border-2 border-dashed border-border p-8 text-center",
              dragging && "border-primary bg-primary/5",
            )}
          >
            <UploadCloud className="h-10 w-10 text-muted-foreground" aria-hidden="true" />
            <p className="text-sm">{file ? <strong>{file.name}</strong> : "Drag and drop your report here"}</p>
            <input
              ref={inputRef}
              id="file"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              capture="environment"
              className="sr-only"
              aria-label="Choose report file"
              onChange={(e) => choose(e.target.files?.[0])}
            />
            <Button type="button" variant="outline" onClick={() => inputRef.current?.click()}>
              Choose file
            </Button>
          </div>
          <Field label="Report date (optional)" htmlFor="report-date" hint="Leave empty to read it from the report.">
            <Input id="report-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </Field>
          {localError && <p role="alert" className="text-sm text-danger">{localError}</p>}
          {apiErr && (
            <ErrorState
              title={duplicateId ? "Already uploaded" : "Upload failed"}
              message={apiErr.detail}
              action={duplicateId ? <Link className="text-sm text-primary underline" to={`/reports/${duplicateId}`}>Open the existing report</Link> : undefined}
            />
          )}
          <Button className="w-full" disabled={!file || !selected || mutation.isPending} onClick={() => mutation.mutate()}>
            <FileUp className="h-4 w-4" aria-hidden="true" />
            {mutation.isPending ? "Uploading…" : "Upload and analyse"}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
