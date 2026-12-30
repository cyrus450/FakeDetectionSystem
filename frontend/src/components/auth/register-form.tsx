"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { LockKeyhole, Mail, UserRound } from "lucide-react";
import { AuthError, AuthField, AuthSubmit } from "./auth-controls";

import { useAuth } from "@/hooks/use-auth";
import { getApiErrorMessage } from "@/lib/api";

export default function RegisterForm() {

  const router = useRouter();

  const { register } = useAuth();

  const [name, setName] =
    useState("");

  const [email, setEmail] =
    useState("");

  const [password, setPassword] =
    useState("");

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  async function handleRegister(
    e: React.FormEvent<HTMLFormElement>
  ) {

    e.preventDefault();

    setLoading(true);

    setError("");

    try {

      await register(
        name,
        email,
        password
      );

      router.push("/login");

    } catch (err: unknown) {

      setError(getApiErrorMessage(err));

    } finally {

      setLoading(false);

    }

  }

  return (
    <form onSubmit={handleRegister}>
      <AuthField
        label="Full Name"
        icon={UserRound}
        placeholder="Enter your name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />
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
        {loading ? "Creating Account..." : "Create Account"}
      </AuthSubmit>
    </form>
  );
}
