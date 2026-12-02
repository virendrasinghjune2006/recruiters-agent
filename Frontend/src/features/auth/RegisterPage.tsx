import { useState, type FormEvent } from "react";
import { Navigate, Link, useSearchParams } from "react-router-dom";
import { UserPlus } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Wordmark } from "../../components/domain/Wordmark";
import { registerRequest, takeCurrentUser } from "../../lib/auth/authClient";
import { useAuth } from "../../app/AuthContext";

/**
 * Account creation from an admin invitation (plan decision: invite
 * links). The invite token arrives as ?token=inv_… from the emailed
 * link, or is pasted manually. Registration auto-signs the new user in.
 */
export default function RegisterPage() {
  const { status, login } = useAuth();
  const [params] = useSearchParams();
  const inviteFromLink = params.get("token") ?? "";

  const [inviteToken, setInviteToken] = useState(inviteFromLink);
  const [email, setEmail] = useState(params.get("email") ?? "");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === "authed" && !submitting) {
    return <Navigate to="/" replace />;
  }

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const failure = await registerRequest(
      inviteToken.trim(),
      email.trim(),
      password,
      name.trim() || undefined,
    );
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
            Create your JobLens account from an invitation.
          </p>
        </div>

        <form
          onSubmit={onSubmit}
          className="rounded-lg border border-hairline bg-surface p-5 shadow-sm"
        >
          <label className="mb-1.5 block text-[13px] font-medium text-ink" htmlFor="invite">
            Invitation code
          </label>
          <div className="mb-4">
            <Input
              id="invite"
              type="text"
              required
              value={inviteToken}
              onChange={(e) => setInviteToken(e.target.value)}
              placeholder="inv_…"
              invalid={!!error}
              autoComplete="off"
            />
          </div>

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

          <label className="mb-1.5 block text-[13px] font-medium text-ink" htmlFor="name">
            Name <span className="font-normal text-text-muted">(optional)</span>
          </label>
          <div className="mb-4">
            <Input
              id="name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your name"
            />
          </div>

          <label className="mb-1.5 block text-[13px] font-medium text-ink" htmlFor="password">
            Password
          </label>
          <div className="mb-4">
            <Input
              id="password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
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
            icon={<UserPlus size={16} />}
          >
            {submitting ? "Creating account…" : "Create account"}
          </Button>

          <p className="mt-4 text-center text-[13px] text-text-muted">
            Already have an account?{" "}
            <Link to="/login" className="text-brand underline-offset-2 hover:underline">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
