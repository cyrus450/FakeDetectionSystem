import AuthLayout from "@/components/auth/auth-layout";
import AuthCard from "@/components/auth/auth-card";
import RegisterForm from "@/components/auth/register-form";

export default function RegisterPage() {
  return (
    <AuthLayout>
      <AuthCard
        title="Create Account"
        subtitle="Register to start analyzing content."
        footer={
          <>
            Already have an account? <a href="/login">Sign In</a>
          </>
        }
      >
        <RegisterForm />
      </AuthCard>
    </AuthLayout>
  );
}
