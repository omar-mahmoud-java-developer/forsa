import { useEffect, useState } from "react";
import { Briefcase, FileText, KanbanSquare, Languages, Megaphone, Moon, Radar, Settings, ShieldCheck, Sun, Users, Waves } from "lucide-react";
import { api, type Health } from "./lib/api";
import { useT, type Key } from "./lib/i18n";
import { useRoute } from "./lib/router";
import { cn } from "./lib/utils";
import { Button, ErrorBox, Spinner } from "./components/ui";
import Onboarding from "./pages/Onboarding";
import Jobs from "./pages/Jobs";
import Tracker from "./pages/Tracker";
import CvVersions from "./pages/CvVersions";
import Sources from "./pages/Sources";
import SettingsPage from "./pages/Settings";
import Posts from "./pages/Posts";
import People from "./pages/People";

const NAV: { id: string; label: Key; icon: typeof Briefcase }[] = [
  { id: "jobs", label: "nav_jobs", icon: Briefcase },
  { id: "tracker", label: "nav_tracker", icon: KanbanSquare },
  { id: "posts", label: "nav_posts", icon: Megaphone },
  { id: "people", label: "nav_people", icon: Users },
  { id: "cvs", label: "nav_cvs", icon: FileText },
  { id: "sources", label: "nav_sources", icon: Waves },
  { id: "settings", label: "nav_settings", icon: Settings },
];

export default function App() {
  const { t, lang, setLang } = useT();
  const [route, go] = useRoute();
  const [health, setHealth] = useState<Health | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [dark, setDark] = useState(document.documentElement.classList.contains("dark"));

  const refresh = () => api.get<Health>("/api/health").then((h) => { setHealth(h); setErr(null); return h; }).catch((e: Error) => { setErr(e.message); return null; });
  useEffect(() => { void refresh(); }, []);
  useEffect(() => {
    if (health?.run.state !== "running") return;
    const id = setInterval(() => void refresh(), 1500);
    return () => clearInterval(id);
  }, [health?.run.state]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("forsa.theme", next ? "dark" : "light");
  };
  const startRun = () => api.post("/api/runs").then(() => refresh()).catch((e: Error) => setErr(e.message));

  if (err && !health) return <div className="mx-auto max-w-xl p-8"><ErrorBox message={err} onRetry={() => void refresh()} retryLabel={t("retry")} /></div>;
  if (!health) return <Spinner label={t("loading")} />;
  if (!health.set_up) return <Onboarding onDone={() => { void refresh().then(() => startRun()); go("jobs"); }} />;

  const page = route[0];
  const running = health.run.state === "running";
  return (
    <div className="flex min-h-full flex-col md:flex-row">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:rounded focus:bg-panel focus:p-2">Skip to content</a>
      <aside className="radar-bg border-line md:sticky md:top-0 md:h-screen md:w-60 md:border-e" aria-label="Main">
        <div className="flex items-center gap-2 px-5 py-5">
          <Radar className="h-7 w-7 text-accent" aria-hidden />
          <div>
            <p className="font-display text-xl leading-none">Forsa <span className="text-muted">· فرصة</span></p>
            <p className="text-xs text-muted">{t("appTagline")}</p>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col">
          {NAV.map((n) => (
            <a key={n.id} href={`#/${n.id}`} aria-current={page === n.id ? "page" : undefined}
              className={cn("flex shrink-0 items-center gap-3 rounded-lg px-3 py-2 text-sm", page === n.id ? "bg-accent text-accent-fg" : "hover:bg-accent-soft")}>
              <n.icon className="h-4 w-4" aria-hidden />{t(n.label)}
            </a>
          ))}
        </nav>
        <div className="hidden px-5 pt-4 text-xs text-muted md:block">
          <p className="flex items-center gap-1"><ShieldCheck className="h-3.5 w-3.5 text-good" aria-hidden />{health.dry_run ? t("dryRun") : t("live")}</p>
          <p className="mt-1">v{health.version}</p>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex items-center justify-end gap-2 border-b border-line bg-bg/90 px-4 py-3 backdrop-blur">
          {health.run.state === "failed" && <span className="me-auto text-sm text-bad" role="status">{health.run.error}</span>}
          {health.run.state === "done" && health.run.summary && (
            <span className="me-auto text-sm text-muted" role="status">{t("lastRun")}: +{health.run.summary.new_jobs} {t("newJobs")}</span>
          )}
          <Button variant="ghost" size="sm" onClick={() => setLang(lang === "ar" ? "en" : "ar")} aria-label="Language"><Languages className="h-4 w-4" aria-hidden />{t("language")}</Button>
          <Button variant="ghost" size="sm" onClick={toggleTheme} aria-label={t("theme")}>{dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}</Button>
          <Button onClick={startRun} loading={running} data-testid="run-now"><Radar className="h-4 w-4" aria-hidden />{running ? t("running") : t("runNow")}</Button>
        </header>
        <main id="main" className="flex-1 p-4 md:p-6">
          {err && <div className="mb-4"><ErrorBox message={err} /></div>}
          {page === "jobs" && <Jobs selected={route[1]} onSelect={(id) => go(id ? `jobs/${encodeURIComponent(id)}` : "jobs")} runKey={health.run.finished ?? ""} onRun={startRun} running={running} />}
          {page === "tracker" && <Tracker />}
          {page === "cvs" && <CvVersions />}
          {page === "posts" && <Posts />}
          {page === "people" && <People />}
          {page === "sources" && <Sources runKey={health.run.finished ?? ""} />}
          {page === "settings" && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}
