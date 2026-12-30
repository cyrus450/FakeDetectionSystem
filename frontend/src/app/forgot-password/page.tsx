import AuthLayout from "@/components/auth/auth-layout";
import RecoveryForm from "@/components/auth/recovery-form";

export default async function ForgotPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const { next } = await searchParams;
  const back =
    typeof next === "string" && /^\/(?![\\/])/.test(next)
      ? `/login?next=${encodeURIComponent(next)}`
      : "/login";
  return (
    <AuthLayout>
      <RecoveryForm back={back} />
    </AuthLayout>
  );
}
