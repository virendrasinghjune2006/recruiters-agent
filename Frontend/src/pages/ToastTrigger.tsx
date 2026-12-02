import { Button } from "../components/ui/Button";
import { useToast } from "../components/ui/Toast";

/** Small helper on the gate page to verify toasts. */
export function ToastTrigger() {
  const toast = useToast();
  return (
    <>
      <Button size="sm" onClick={() => toast("Saved — the change is live", "success")}>
        Success toast
      </Button>
      <Button size="sm" onClick={() => toast("Can't reach the backend", "error")}>
        Error toast
      </Button>
    </>
  );
}
