"use client";

import { useRef, useState, type DragEvent } from "react";
import { useRouter } from "next/navigation";
import { FileUp, Upload } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { uploadPdf } from "@/lib/api";
import { MAX_UPLOAD_MB, type DocumentDetail } from "@/lib/library";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { errorLabel } from "./doc-status";

/**
 * Pick or drop a PDF, send it with a progress bar, then open its page where the
 * analysis progress is shown. The browser checks are a courtesy only: the server
 * checks the real file type, size and integrity again.
 */
export function UploadZone({
  labels,
  locale,
  courseId,
  variant = "button",
  buttonLabel,
}: {
  labels: Dictionary["library"];
  locale: LanguageCode;
  courseId?: string;
  variant?: "button" | "zone";
  buttonLabel?: string;
}) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [percent, setPercent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const busy = percent !== null;

  async function send(file: File | undefined) {
    if (!file || busy) return;
    setError(null);
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024)
      return setError(errorLabel(labels, "file_too_large"));
    if (file.type && file.type !== "application/pdf" && !/\.pdf$/i.test(file.name)) {
      return setError(errorLabel(labels, "not_a_pdf"));
    }

    setPercent(0);
    const result = await uploadPdf<DocumentDetail>(file, courseId, setPercent);
    if (input.current) input.current.value = "";
    if (!result.ok) {
      setPercent(null);
      return setError(errorLabel(labels, result.code));
    }
    router.push(`/${locale}/documents/${result.data.id}`);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    void send(event.dataTransfer.files[0]);
  }

  const picker = (
    <input
      ref={input}
      type="file"
      accept="application/pdf,.pdf"
      className="sr-only"
      tabIndex={-1}
      aria-hidden="true"
      onChange={(e) => void send(e.target.files?.[0])}
    />
  );
  const status = busy ? format(labels.upload.uploading, { percent }) : null;
  const errorLine = error && (
    <p role="alert" className="max-w-sm text-sm text-destructive">
      {error}
    </p>
  );

  if (variant === "zone") {
    return (
      <div className="flex flex-col gap-2">
        <button
          type="button"
          disabled={busy}
          onClick={() => input.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "flex w-full flex-col items-center gap-3 rounded-2xl border-2 border-dashed border-input bg-card px-6 py-10 text-center transition-colors",
            "hover:border-primary/60 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
            dragging && "border-primary bg-accent",
          )}
        >
          <span className="grid size-12 place-items-center rounded-xl bg-accent text-primary">
            <FileUp className="size-6" aria-hidden="true" />
          </span>
          <span className="font-medium">{status ?? buttonLabel ?? labels.upload.choose}</span>
          {busy ? (
            <span className="h-1.5 w-48 overflow-hidden rounded-full bg-muted" aria-hidden="true">
              <span className="block h-full bg-primary" style={{ width: `${percent}%` }} />
            </span>
          ) : (
            <span className="text-sm text-muted-foreground">{labels.upload.hint}</span>
          )}
        </button>
        <span aria-live="polite" className="sr-only">
          {status}
        </span>
        {picker}
        {errorLine}
      </div>
    );
  }

  return (
    <div className="flex flex-col items-start gap-2">
      <Button
        size="lg"
        className="h-11 px-5 text-[0.95rem]"
        disabled={busy}
        onClick={() => input.current?.click()}
      >
        <Upload aria-hidden="true" />
        <span aria-live="polite">{status ?? buttonLabel ?? labels.upload.choose}</span>
      </Button>
      {picker}
      {errorLine}
    </div>
  );
}
