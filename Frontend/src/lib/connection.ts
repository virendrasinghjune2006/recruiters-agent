/**
 * Global backend-connectivity store (module-scope singleton, external store
 * pattern). Set from the QueryCache subscription in app providers; consumed
 * by the AppShell banner via useSyncExternalStore.
 *
 * "Disconnected" means the last completed fetch of at least one query failed
 * at the network level (including 5xx). A 4xx (e.g. 404) does NOT flip the
 * flag — those are per-resource errors, not connectivity.
 */

type Listener = () => void;

const listeners = new Set<Listener>();
let disconnected = false;

export function setDisconnected(value: boolean): void {
  if (value === disconnected) return;
  disconnected = value;
  listeners.forEach((l) => l());
}

export function isDisconnected(): boolean {
  return disconnected;
}

export function subscribeConnection(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
