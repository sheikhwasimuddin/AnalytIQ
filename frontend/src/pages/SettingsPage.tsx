import { Moon, Shield, Sun, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { Badge } from "../components/Badge";

export function SettingsPage() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Settings
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Account profile, theme preferences, and platform connection details
        </p>
      </div>

      <div className="surface-card space-y-4 p-6">
        <div className="flex items-center gap-3">
          <User className="h-5 w-5 text-brand-500" />
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Account Profile</h2>
        </div>
        <div className="grid gap-3 text-xs sm:grid-cols-2">
          <div>
            <p className="text-slate-400">Full Name</p>
            <p className="font-semibold text-slate-900 dark:text-white">{user?.full_name}</p>
          </div>
          <div>
            <p className="text-slate-400">Email</p>
            <p className="font-semibold text-slate-900 dark:text-white">{user?.email}</p>
          </div>
          <div>
            <p className="text-slate-400">Role</p>
            <Badge variant="brand" className="mt-1 capitalize">
              {user?.role}
            </Badge>
          </div>
          <div>
            <p className="text-slate-400">Database Backend</p>
            <Badge variant="success" className="mt-1">
              PostgreSQL 16 (Strict)
            </Badge>
          </div>
        </div>
      </div>

      <div className="surface-card flex items-center justify-between p-6">
        <div className="flex items-center gap-3">
          {theme === "dark" ? <Moon className="h-5 w-5 text-brand-400" /> : <Sun className="h-5 w-5 text-amber-500" />}
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Appearance</h2>
            <p className="text-xs text-slate-500">Current theme: {theme}</p>
          </div>
        </div>
        <button onClick={toggleTheme} className="btn-secondary text-xs">
          Switch to {theme === "dark" ? "Light" : "Dark"} Mode
        </button>
      </div>

      <div className="surface-card flex items-start gap-3 p-6 text-xs text-slate-500 dark:text-slate-400">
        <Shield className="mt-0.5 h-5 w-5 shrink-0 text-emerald-500" />
        <p>
          Authentication uses HS256 JWT access &amp; refresh tokens with bcrypt-hashed passwords.
          Interactive API docs are available at{" "}
          <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="font-semibold text-brand-600 hover:underline dark:text-brand-400">
            http://localhost:8000/docs
          </a>
          .
        </p>
      </div>
    </div>
  );
}
