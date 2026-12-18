"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiPost, safeNextPath } from "@/lib/api";
import type { CurrentUser } from "@/lib/auth";
import { inLanguage, languageAtSignIn } from "@/lib/language-choice";
import { Button } from "@/components/ui/button";
import { authErrorMessage } from "./auth-error";
import { Field, FormAlert, PasswordField } from "./form-parts";

type AuthDict = Dictionary["auth"];

interface FormProps {
  t: AuthDict;
  locale: LanguageCode;
}

function Heading({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-8">
      <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight">{title}</h1>
      <p className="mt-2 text-muted-foreground">{subtitle}</p>
    </div>
  );
}

function SwitchLine({ text, href, link }: { text: string; href: string; link: string }) {
  return (
    <p className="mt-8 text-sm text-muted-foreground">
      {text}{" "}
      <Link href={href} className="font-medium text-primary underline-offset-4 hover:underline">
        {link}
      </Link>
    </p>
  );
}

function Submit({ pending, children }: { pending: boolean; children: ReactNode }) {
  return (
    <Button
      type="submit"
      size="lg"
      disabled={pending}
      aria-busy={pending}
      className="h-11 w-full rounded-xl text-[0.95rem]"
    >
      {children}
    </Button>
  );
}

/** Shared submit logic: one request at a time, errors turned into sentences. */
function useSubmit(t: AuthDict) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run<T>(path: string, body: unknown, onSuccess: (data: T) => void | Promise<void>) {
    setPending(true);
    setError(null);
    const result = await apiPost<T>(path, body);
    if (result.ok) {
      await onSuccess(result.data);
    } else {
      setError(authErrorMessage(t.errors, result.code, result.retryAfter));
      setPending(false);
    }
  }
  return { pending, error, run };
}

export function LoginForm({ t, locale }: FormProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { pending, error, run } = useSubmit(t);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = { email: form.get("email"), password: form.get("password") };
    void run<CurrentUser>("/auth/login", body, async (user) => {
      const language = await languageAtSignIn(user, locale);
      const next = safeNextPath(searchParams.get("next"), `/${locale}`);
      router.replace(inLanguage(next, language));
      router.refresh();
    });
  }

  return (
    <>
      <Heading title={t.loginTitle} subtitle={t.loginSubtitle} />
      <form onSubmit={onSubmit} className="flex flex-col gap-5" noValidate={false}>
        {error && <FormAlert>{error}</FormAlert>}
        <Field label={t.email} name="email" type="email" autoComplete="email" required dir="ltr" />
        <div className="flex flex-col gap-2">
          <PasswordField
            label={t.password}
            name="password"
            autoComplete="current-password"
            required
            showLabel={t.showPassword}
            hideLabel={t.hidePassword}
          />
          <Link
            href={`/${locale}/forgot-password`}
            className="w-fit text-sm text-primary underline-offset-4 hover:underline"
          >
            {t.forgotLink}
          </Link>
        </div>
        <Submit pending={pending}>{t.loginAction}</Submit>
      </form>
      <SwitchLine text={t.noAccount} href={`/${locale}/register`} link={t.toRegister} />
    </>
  );
}

export function RegisterForm({ t, locale }: FormProps) {
  const router = useRouter();
  const { pending, error, run } = useSubmit(t);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run<CurrentUser>(
      "/auth/register",
      {
        email: form.get("email"),
        password: form.get("password"),
        display_name: form.get("display_name") || null,
        language: locale, // the interface language becomes the account's language
      },
      async (user) => {
        router.replace(`/${await languageAtSignIn(user, locale)}`);
        router.refresh();
      },
    );
  }

  return (
    <>
      <Heading title={t.registerTitle} subtitle={t.registerSubtitle} />
      <form onSubmit={onSubmit} className="flex flex-col gap-5">
        {error && <FormAlert>{error}</FormAlert>}
        <Field
          label={t.displayName}
          optional={t.optional}
          name="display_name"
          autoComplete="given-name"
          maxLength={120}
        />
        <Field label={t.email} name="email" type="email" autoComplete="email" required dir="ltr" />
        <PasswordField
          label={t.password}
          name="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          hint={t.passwordHint}
          showLabel={t.showPassword}
          hideLabel={t.hidePassword}
        />
        <Submit pending={pending}>{t.registerAction}</Submit>
      </form>
      <SwitchLine text={t.hasAccount} href={`/${locale}/login`} link={t.toLogin} />
    </>
  );
}

export function ForgotPasswordForm({ t, locale }: FormProps) {
  const { pending, error, run } = useSubmit(t);
  const [sentTo, setSentTo] = useState<string | null>(null);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("email") ?? "");
    run("/auth/password/forgot", { email }, () => setSentTo(email));
  }

  return (
    <>
      <Heading title={t.forgotTitle} subtitle={t.forgotSubtitle} />
      {sentTo ? (
        <FormAlert tone="success">{format(t.forgotSent, { email: sentTo })}</FormAlert>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-5">
          {error && <FormAlert>{error}</FormAlert>}
          <Field
            label={t.email}
            name="email"
            type="email"
            autoComplete="email"
            required
            dir="ltr"
          />
          <Submit pending={pending}>{t.forgotAction}</Submit>
        </form>
      )}
      <SwitchLine text="" href={`/${locale}/login`} link={t.backToLogin} />
    </>
  );
}

export function ResetPasswordForm({ t, locale }: FormProps) {
  const token = useSearchParams().get("token");
  const { pending, error, run } = useSubmit(t);
  const [done, setDone] = useState(false);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = new FormData(event.currentTarget).get("password");
    run("/auth/password/reset", { token, password }, () => setDone(true));
  }

  if (!token) {
    return (
      <>
        <Heading title={t.resetTitle} subtitle={t.resetSubtitle} />
        <FormAlert>{t.resetMissingToken}</FormAlert>
        <SwitchLine text="" href={`/${locale}/forgot-password`} link={t.requestNewLink} />
      </>
    );
  }

  return (
    <>
      <Heading title={t.resetTitle} subtitle={t.resetSubtitle} />
      {done ? (
        <FormAlert tone="success">{t.resetDone}</FormAlert>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-5">
          {error && <FormAlert>{error}</FormAlert>}
          <PasswordField
            label={t.newPassword}
            name="password"
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={128}
            hint={t.passwordHint}
            showLabel={t.showPassword}
            hideLabel={t.hidePassword}
          />
          <Submit pending={pending}>{t.resetAction}</Submit>
        </form>
      )}
      <SwitchLine text="" href={`/${locale}/login`} link={done ? t.toLogin : t.backToLogin} />
    </>
  );
}
