"use client";

import { useState, type FormEvent } from "react";
import { KeyRound, LockKeyhole, Mail } from "lucide-react";
import Link from "next/link";
import AuthService from "@/services/auth.service";
import { getApiErrorMessage } from "@/lib/api";
import AuthCard from "./auth-card";
import { AuthError, AuthField, AuthSubmit } from "./auth-controls";
import styles from "./auth.module.css";

export default function RecoveryForm({ back }: { back: string }) {
  const [step, setStep] = useState<"request" | "local" | "email" | "done">(
    "request",
  );
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    const fields = new FormData(event.currentTarget);
    try {
      if (step === "request") {
        setStep(await AuthService.requestReset(email.trim()));
        return;
      }
      const password = String(fields.get("password"));
      if (password !== fields.get("confirm"))
        return setError("The passwords don’t match.");
      if (
        Array.from(password).length < 12 ||
        new TextEncoder().encode(password).length > 72
      ) {
        return setError(
          "Use at least 12 characters and at most 72 UTF-8 bytes.",
        );
      }
      await AuthService.resetPassword(
        email.trim(),
        String(fields.get("code")).trim(),
        password,
      );
      setStep("done");
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (step === "done") {
    return (
      <AuthCard
        title="Password updated"
        subtitle="Sign in with your new password to continue."
        footer={<Link href={back}>Sign in</Link>}
      >
        <p role="status" className={styles.note}>
          Your saved reports and uploads are still in your account.
        </p>
      </AuthCard>
    );
  }

  const requesting = step === "request";
  return (
    <AuthCard
      title={requesting ? "Forgot password?" : "Reset password"}
      subtitle={
        requesting
          ? "Enter the email address you used to sign up."
          : "Your code works once and expires in 15 minutes."
      }
      footer={<Link href={back}>Back to sign in</Link>}
    >
      <form key={step} method="post" onSubmit={submit}>
        {requesting ? (
          <AuthField
            label="Email"
            icon={Mail}
            type="email"
            autoComplete="email"
            required
            placeholder="Enter your email"
            value={email}
            disabled={busy}
            onChange={(e) => setEmail(e.target.value)}
          />
        ) : (
          <>
            <div role="status" className={styles.note}>
              {step === "local" ? (
                <>
                  Email delivery is off. Ask your administrator to enable reset
                  emails or issue a private code for <strong>{email}</strong>.
                </>
              ) : (
                <>
                  If <strong>{email}</strong> is registered, check your inbox
                  and spam folder for a code. Wait one minute before requesting
                  another.
                </>
              )}
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setStep("request");
                  setError("");
                }}
              >
                {step === "local"
                  ? "Change email"
                  : "Change email or request another code"}
              </button>
            </div>
            <AuthField
              label="Reset code"
              icon={KeyRound}
              name="code"
              autoComplete="one-time-code"
              autoCapitalize="none"
              spellCheck={false}
              placeholder="Paste your code"
              required
              autoFocus
            />
            <AuthField
              label="New password"
              icon={LockKeyhole}
              name="password"
              type="password"
              autoComplete="new-password"
              placeholder="At least 12 characters"
              required
              minLength={12}
            />
            <AuthField
              label="Confirm password"
              icon={LockKeyhole}
              name="confirm"
              type="password"
              autoComplete="new-password"
              placeholder="Repeat your new password"
              required
            />
          </>
        )}
        {error && <AuthError message={error} />}
        <AuthSubmit loading={busy}>
          {busy ? "Please wait…" : requesting ? "Continue" : "Reset password"}
        </AuthSubmit>
      </form>
    </AuthCard>
  );
}
