import ForgotPasswordForm from "./form";

interface ForgotPasswordPageProps {
  searchParams: Promise<{ email?: string | string[] }>;
}

export default async function ForgotPasswordPage({ searchParams }: ForgotPasswordPageProps) {
  const params = await searchParams;
  const email = typeof params.email === "string" ? params.email : "";
  return <ForgotPasswordForm initialEmail={email} />;
}
