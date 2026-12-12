"use client";

import { useState } from "react";
import { Upload } from "lucide-react";
import { Button } from "@/components/ui/button";

/** Import arrives in phase 3; until then the button says so instead of pretending. */
export function UploadButton({ label, notice }: { label: string; notice: string }) {
  const [showNotice, setShowNotice] = useState(false);
  return (
    <div className="flex flex-col items-start gap-2">
      <Button size="lg" className="h-11 px-5 text-[0.95rem]" onClick={() => setShowNotice(true)}>
        <Upload aria-hidden="true" />
        {label}
      </Button>
      {showNotice && (
        <p role="status" className="max-w-xs text-sm text-muted-foreground">
          {notice}
        </p>
      )}
    </div>
  );
}
