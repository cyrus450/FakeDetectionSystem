"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { LockKeyhole, Mail } from "lucide-react";
import { AuthError, AuthField, AuthSubmit } from "./auth-controls";

import { useAuth } from "@/hooks/use-auth";
import { getApiErrorMessage } from "@/lib/api";

export default function LoginForm() {

  const router = useRouter();
  const searchParams = useSearchParams();

  const { login } = useAuth();

  const [email, setEmail] = useState("");

  const [password, setPassword] = useState("");

  const [loading, setLoading] = useState(false);

  const [error, setError] = useState("");

  async function handleLogin(
    e: React.FormEvent<HTMLFormElement>
  ) {

    e.preventDefault();

    setLoading(true);

    setError("");

    try {

      await login(
        email,
        password
      );

      router.replace(searchParams.get("next") || "/dashboard");

    } catch (err) {

      setError(getApiErrorMessage(err));

    } finally {

      setLoading(false);

    }

  }

  return (
    <form onSubmit={handleLogin}>
      <AuthField
        label="Email"
        icon={Mail}
        type="email"
        placeholder="Enter your email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
      />
      <AuthField
        label="Password"
        icon={LockKeyhole}
        type="password"
        placeholder="Enter your password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
      />
      {error && <AuthError message={error} />}
      <AuthSubmit loading={loading}>
        {loading ? "Signing In..." : "Sign In"}
      </AuthSubmit>
    </form>
  );
}
