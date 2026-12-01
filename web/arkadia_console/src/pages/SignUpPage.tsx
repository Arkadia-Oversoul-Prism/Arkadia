/**
 * Create an account.
 *
 * The console shipped only a sign-in form: Firebase could authenticate an
 * existing account, but nothing in the product could create one, so a new user
 * had no way in. The archived Prism's Living Gate carried "Create free Arkadia
 * profile" and the console's inventory reconciled that route to the sign-in
 * surface — the sign-in *form* was recovered, the creation *path* was not.
 *
 * This surface is that path, and it creates no second identity system:
 *
 *   - Firestore / Firebase Auth is the identity provider, exactly as on the
 *     sign-in surface. `AuthContext.signUp` calls
 *     `createUserWithEmailAndPassword` and then hydrates the same canonical
 *     `/api/me` profile every other surface reads;
 *   - there is still no development bypass: when Firebase is not configured
 *     this page says so and offers no credential path;
 *   - a created account lands where a signed-in one does — the remembered
 *     destination when there is one, the unified workspace otherwise.
 *
 * The form collects a display name for the profile; the name is a label, not a
 * credential, and a failed profile update never invalidates the account.
 */
import { FormEvent, useState } from "react";
import { Page, Panel } from "../components/ui";
import { useAuth } from "../contexts/AuthContext";
import { consumeReturnTo } from "../lib/returnTo";
import type { SurfaceId } from "../lib/surfaces";

export function SignUpPage({ onNavigate }: { onNavigate: (id: SurfaceId, section?: string) => void }) {
  const { signUp, firebaseConfigured, identityError } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setLocalError(null);
    try {
      await signUp(email, password, displayName);
      // Only a confirmed creation crosses back, and the destination is spent
      // only once the account exists — a failed creation neither navigates nor
      // consumes the remembered destination.
      const destination = consumeReturnTo(window.location.search);
      if (destination) onNavigate(destination.surface, destination.section);
      else onNavigate("workspace");
    } catch (error) {
      setLocalError(error instanceof Error ? error.message : "Account creation failed.");
    } finally {
      setBusy(false);
    }
  }

  const error = localError ?? identityError;

  return (
    <Page
      title="Create an account"
      subtitle="One Arkadia identity across the workspace, the canvas and every governed capability."
    >
      <Panel className="mx-auto max-w-md">
        {!firebaseConfigured ? (
          <p className="text-sm text-amber-200/80">
            Authentication is not configured on this deployment. Account creation is unavailable.
          </p>
        ) : (
          <form onSubmit={submit} className="space-y-3">
            <div className="flex gap-2 border-b border-white/10 pb-2">
              <button
                type="button"
                data-testid="tab-signup"
                className="rounded px-2 py-1 font-mono text-[11px] uppercase tracking-widest text-gold"
              >
                Create account
              </button>
            </div>
            <label className="block">
              <span className="mb-1 block font-mono text-[10px] uppercase tracking-widest text-white/40">
                Display name
              </span>
              <input
                data-testid="input-name-signup"
                type="text"
                autoComplete="name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                className="w-full rounded border border-white/15 bg-black/30 px-3 py-2 text-sm text-white/90 outline-none focus:border-gold/60"
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-mono text-[10px] uppercase tracking-widest text-white/40">
                Email
              </span>
              <input
                data-testid="input-email-signup"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded border border-white/15 bg-black/30 px-3 py-2 text-sm text-white/90 outline-none focus:border-gold/60"
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-mono text-[10px] uppercase tracking-widest text-white/40">
                Password
              </span>
              <input
                data-testid="input-password-signup"
                type="password"
                autoComplete="new-password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded border border-white/15 bg-black/30 px-3 py-2 text-sm text-white/90 outline-none focus:border-gold/60"
              />
              <span className="mt-1 block text-[11px] text-white/35">
                At least 6 characters. Firebase is the identity provider; Arkadia never stores
                your password.
              </span>
            </label>
            <button
              data-testid="button-signup"
              type="submit"
              disabled={busy}
              className="w-full rounded border border-gold/40 bg-gold/10 px-3 py-2 font-mono text-[11px] uppercase tracking-widest text-gold disabled:opacity-50"
            >
              {busy ? "Creating account…" : "Create account"}
            </button>
            {error && <p className="text-xs text-amber-200/80">{error}</p>}
            <p className="text-center text-[11.5px] text-white/40">
              Already have an account?{" "}
              <button
                type="button"
                data-testid="signup-go-signin"
                onClick={() => onNavigate("login")}
                className="text-gold/80 underline-offset-2 transition hover:text-gold"
              >
                Sign in
              </button>
            </p>
          </form>
        )}
      </Panel>
    </Page>
  );
}
