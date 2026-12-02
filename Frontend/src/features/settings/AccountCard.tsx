import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogOut } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Card } from "./SettingsCard";
import { useAuth } from "../../app/AuthContext";

/**
 * Account & access (Settings, auth plan step 4). Shows the verified
 * identity from the access JWT the auth middleware validated on this
 * request, plus the sign-out control.
 *
 * Identity claims come from the backend access token (sub/email/name/
 * is_admin/scopes) — contract §12; created_at is NOT in the claims,
 * so the card never invents it.
 */
export function AccountCard() {
  const { user, logout } = useAuth();
  const [signingOut, setSigningOut] = useState(false);
  const navigate = useNavigate();

  if (!user) return null;

  return (
    <Card label="Account">
      <div className="space-y-3">
        <div className="rounded-md border border-hairline bg-canvas px-3 py-2.5">
          <p className="text-[13px] font-medium text-ink">
            {user.name ?? user.email}
          </p>
          <p className="text-[11px] text-text-muted">
            {user.email} {user.is_admin ? "· Admin" : ""}
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          icon={<LogOut size={14} aria-hidden="true" />}
          loading={signingOut}
          onClick={() => {
            setSigningOut(true);
            void logout().then(() => void navigate("/login", { replace: true }));
          }}
        >
          Sign out
        </Button>
      </div>
    </Card>
  );
}
