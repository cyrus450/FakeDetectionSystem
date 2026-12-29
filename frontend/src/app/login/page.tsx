import { Suspense } from "react";
import AuthLayout from "@/components/auth/auth-layout";
import AuthCard from "@/components/auth/auth-card";
import LoginForm from "@/components/auth/login-form";

export default function LoginPage() {
  return (
    <AuthLayout>
      <AuthCard
        title="Welcome Back"
        subtitle="Sign in to your account to continue."
        footer={
          <>
            Don&apos;t have an account? <a href="/register">Register</a>
          </>
        }
      >
        <Suspense fallback={<p className="text-center text-sm text-zinc-400">Loading sign in…</p>}>
          <LoginForm />
        </Suspense>
      </AuthCard>
    </AuthLayout>
  );
}
