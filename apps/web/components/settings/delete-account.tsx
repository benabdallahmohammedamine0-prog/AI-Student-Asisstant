"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiPost } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PasswordField } from "@/components/auth/form-parts";
import { errorLabel } from "@/components/library/doc-status";

/** Right to erasure (spec §10.1): asks for the password again, then wipes everything. */
export function DeleteAccount({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const router = useRouter();
  const t = dict.settings;
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("password") ?? "");
    setBusy(true);
    const result = await apiPost("/auth/delete-account", { password });
    setBusy(false);
    if (!result.ok) return setError(errorLabel(dict.library, result.code));
    router.replace(`/${locale}/register`);
    router.refresh();
  }

  return (
    <form onSubmit={submit} className="flex max-w-md flex-col gap-4">
      <PasswordField
        name="password"
        label={t.deletePassword}
        autoComplete="current-password"
        required
        showLabel={dict.auth.showPassword}
        hideLabel={dict.auth.hidePassword}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button type="submit" variant="destructive" disabled={busy} className="self-start">
        {t.deleteAction}
      </Button>
    </form>
  );
}
