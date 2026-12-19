import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { useTheme } from "../contexts/ThemeContext";
import { Badge, SectionHeading } from "../components/ui";

type ThemeOption = "light" | "dark";

const THEME_OPTIONS: { value: ThemeOption; label: string; hint: string }[] = [
  { value: "light", label: "Light", hint: "Bright canvas for daytime desks" },
  {
    value: "dark",
    label: "Dark",
    hint: "Low-glare terminal for long sessions",
  },
];

export function Settings() {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();

  const email = user?.email ?? "";

  const initials = (user?.name ?? "Trader")
    .split(" ")
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <div className="space-y-8">
      <SectionHeading
        eyebrow="Workspace"
        title="Settings"
        subtitle="Your account, appearance and session."
      />

      <section className="am-card p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-semibold text-ink">
              Profile
            </h2>
            <p className="mt-1 text-sm text-ink-muted">
              From your account. Editing the profile is not available yet.
            </p>
          </div>
        </div>

        <div className="mt-6 flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-soft font-display text-xl font-semibold text-brand">
            {initials}
          </div>
          <div>
            <p className="font-medium text-ink">
              {user?.name ?? "AlphaMind Trader"}
            </p>
            <p className="text-sm text-ink-muted">{email || "N/A"}</p>
          </div>
        </div>
      </section>

      <section className="am-card p-6">
        <h2 className="font-display text-lg font-semibold text-ink">
          Appearance
        </h2>
        <p className="mt-1 text-sm text-ink-muted">
          Choose how the terminal renders for you.
        </p>

        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {THEME_OPTIONS.map((option) => {
            const active = theme === option.value;
            return (
              <button
                key={option.value}
                type="button"
                onClick={() => setTheme(option.value)}
                className={`rounded-xl border p-4 text-left transition ${
                  active
                    ? "border-brand bg-brand-soft"
                    : "border-line bg-surface-2 hover:border-line-strong"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-ink">{option.label}</span>
                  {active && <Badge tone="brand">Active</Badge>}
                </div>
                <p className="mt-1 text-sm text-ink-muted">{option.hint}</p>
              </button>
            );
          })}
        </div>
      </section>

      <section className="am-card p-6">
        <div className="flex items-start justify-between gap-4">
          <h2 className="font-display text-lg font-semibold text-ink">
            Notifications
          </h2>
          <Badge tone="neutral">Not available yet</Badge>
        </div>
        <p className="mt-1 text-sm text-ink-muted">
          AlphaMind does not send email or push notifications. Paper order fills
          show on the Trading page and risk figures on the Risk page.
        </p>
      </section>

      <section className="am-card border-neg/40 p-6">
        <h2 className="font-display text-lg font-semibold text-ink">Session</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Sign out of this device. Your strategies and data remain safe.
        </p>
        <div className="mt-5">
          <button
            type="button"
            onClick={handleLogout}
            className="am-btn border border-neg/50 text-neg hover:bg-neg-soft"
          >
            Sign out
          </button>
        </div>
      </section>
    </div>
  );
}

export default Settings;
