import { useState, type FormEvent } from "react";
import { Navigate, Link, useSearchParams } from "react-router-dom";
import { LogIn } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Wordmark } from "../../components/domain/Wordmark";
import { loginRequest, takeCurrentUser } from "../../lib/auth/authClient";
import { useAuth } from "../../app/AuthContext";

/**
 * Login screen (plan §4). The access JWT stays in memory; the session
 * rides the HttpOnly refresh cookie the backend sets in the response.
 */
export default function LoginPage() {
  const { status, login } = useAuth();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "authed") {
    return <Navigate to={params.get("next") ?? "/"} replace />;
  }

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const failure = await loginRequest(email.trim(), password);
    setSubmitting(false);
    if (failure) {
      setError(failure);
      return;
    }
    const user = takeCurrentUser();
    if (user) login(user);
  };

  return (
    <main className="flex min-h-svh items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center gap-2">
          <Wordmark />
          <p className="text-sm text-text-muted">
            Sign in to the JobLens workspace.
          </p>
        </div>

        <form
          onSubmit={onSubmit}
          className="rounded-lg border border-hairline bg-surface p-5 shadow-sm"
        >
          <label className="mb-1.5 block text-[13px] font-medium text-ink" htmlFor="email">
            Email
          </label>
          <div className="mb-4">
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@domain.com"
              invalid={!!error}
            />
          </div>

          <label className="mb-1.5 block text-[13px] font-medium text-ink" htmlFor="password">
            Password
          </label>
          <div className="mb-4">
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Your password"
              invalid={!!error}
            />
          </div>

          {error && (
            <p className="mb-4 rounded-md border border-failed bg-surface-alt px-3 py-2 text-[13px] text-failed">
              {error}
            </p>
          )}

          <Button
            type="submit"
            variant="primary"
            className="w-full"
            loading={submitting}
            icon={<LogIn size={16} />}
          >
            {submitting ? "Signing in…" : "Sign in"}
          </Button>

          <p className="mt-4 text-center text-[13px] text-text-muted">
            Have an invitation?{" "}
            <Link to="/register" className="text-brand underline-offset-2 hover:underline">
              Create your account
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
