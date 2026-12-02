import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { useToast } from "../../components/ui/Toast";
import { copyText } from "../../lib/copy";

const COPIED_CONFIRM_MS = 2400;

/**
 * The primary action of the MCP page (§6): copies the real endpoint URL,
 * shows immediate "Copied ✓" feedback + toast, never navigates, and — if
 * the browser blocks clipboard access entirely — falls back to a manual
 * select-and-copy presentation instead of failing silently.
 */
export function CopyMcpUrlButton({ url }: { url: string }) {
  const toast = useToast();
  const [copied, setCopied] = useState(false);
  const [showFallback, setShowFallback] = useState(false);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const onCopy = async () => {
    const ok = await copyText(url);
    if (ok) {
      setCopied(true);
      setShowFallback(false);
      toast("MCP URL copied to clipboard");
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => setCopied(false), COPIED_CONFIRM_MS);
    } else {
      // Full fallback (§6): keep the user on the page, make the URL
      // selectable, and say exactly what to do instead.
      setShowFallback(true);
      toast("Clipboard unavailable — copy the URL manually", "error");
    }
  };

  return (
    <div className="w-full sm:w-auto">
      <Button
        variant={copied ? "secondary" : "primary"}
        icon={copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
        onClick={() => void onCopy()}
        aria-label={copied ? "Copied MCP URL" : `Copy MCP URL ${url}`}
        className="w-full sm:w-auto"
      >
        {copied ? "Copied ✓" : "Copy URL"}
      </Button>
      <span className="sr-only" aria-live="polite">
        {copied ? "MCP URL copied" : null}
      </span>

      {showFallback ? (
        /* Manual-copy fallback — Tailwind quirk: width on the wrapper div. */
        <div className="mt-2 rounded-md border border-hairline bg-canvas px-3 py-2.5">
          <label htmlFor="mcp-manual-copy" className="microcaps">
            Copy manually
          </label>
          <div className="mt-1.5 w-full">
            <input
              id="mcp-manual-copy"
              readOnly
              value={url}
              onFocus={(e) => e.currentTarget.select()}
              className="w-full rounded-md border border-hairline bg-surface px-2.5 py-1.5 font-mono text-[12px] text-ink outline-none focus:border-brand"
              aria-describedby="mcp-manual-copy-hint"
            />
          </div>
          <p id="mcp-manual-copy-hint" className="mt-1 text-[11px] text-text-muted">
            Clipboard access was blocked — click the URL to select it, then
            press Ctrl/Cmd + C.
          </p>
        </div>
      ) : null}
    </div>
  );
}
