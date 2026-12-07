import { useEffect, useMemo, useState } from "react";
import { Copy, ExternalLink, EyeOff, Radar, Search, ShieldAlert, Sparkles } from "lucide-react";
import { api, type JobDetail, type JobLight, type Match, type TailorResult } from "@/lib/api";
import { useT, type Key } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { cn, daysAgo, fileUrl } from "@/lib/utils";
import { Badge, Button, Card, Empty, ErrorBox, Input, ScoreDial, Select, Spinner, Switch } from "@/components/ui";

type Filters = { q: string; source: string; min_score: number; location: string; remote: boolean; days: number; tier: string };
const EMPTY: Filters = { q: "", source: "", min_score: 0, location: "", remote: false, days: 0, tier: "" };

export default function Jobs({ selected, onSelect, runKey, onRun, running }: { selected?: string; onSelect: (id?: string) => void; runKey: string; onRun: () => void; running: boolean }) {
  const { t } = useT();
  const [f, setF] = useState<Filters>(() => ({ ...EMPTY, ...JSON.parse(localStorage.getItem("forsa.filters") || "{}") }));
  useEffect(() => localStorage.setItem("forsa.filters", JSON.stringify(f)), [f]);
  const qs = useMemo(() => new URLSearchParams(Object.entries({ ...f, limit: 200 }).filter(([, v]) => v !== "" && v !== 0 && v !== false).map(([k, v]) => [k, String(v)])).toString(), [f]);
  const list = useAsync(() => api.get<{ total: number; sources: string[]; items: JobLight[] }>(`/api/jobs?${qs}`), [qs, runKey]);
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => setF((x) => ({ ...x, [k]: v }));
  const filtered = JSON.stringify(f) !== JSON.stringify(EMPTY);

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <section aria-label={t("nav_jobs")} className={cn("min-w-0 space-y-3", selected && "hidden xl:block")}>
        <Card className="grid grid-cols-2 gap-2 p-3 md:grid-cols-4">
          <div className="relative col-span-2">
            <Search className="pointer-events-none absolute start-3 top-3 h-4 w-4 text-muted" aria-hidden />
            <Input aria-label={t("search")} placeholder={t("search")} className="ps-9" value={f.q} onChange={(e) => set("q", e.target.value)} data-testid="job-search" />
          </div>
          <Select aria-label={t("source")} value={f.source} onChange={(e) => set("source", e.target.value)}>
            <option value="">{t("allSources")}</option>
            {(list.data?.sources ?? []).map((s) => <option key={s}>{s}</option>)}
          </Select>
          <Select aria-label={t("tier")} value={f.tier} onChange={(e) => set("tier", e.target.value)}>
            <option value="">{t("tier")}: {t("tierAll")}</option>
            <option value="best">{t("tier_best")}</option>
            <option value="stretch">{t("tier_stretch")}</option>
            <option value="skip">{t("tier_skip")}</option>
          </Select>
          <Input aria-label={t("location")} placeholder={t("location")} value={f.location} onChange={(e) => set("location", e.target.value)} />
          <Select aria-label={t("posted")} value={f.days} onChange={(e) => set("days", Number(e.target.value))}>
            <option value={0}>{t("posted")}: {t("anyTime")}</option>
            {[1, 3, 7, 14, 30].map((d) => <option key={d} value={d}>≤ {d} {t("days")}</option>)}
          </Select>
          <label className="flex items-center gap-2 text-sm">
            <span className="whitespace-nowrap">{t("minScore")} {f.min_score}</span>
            <input type="range" min={0} max={100} step={5} value={f.min_score} onChange={(e) => set("min_score", Number(e.target.value))} className="w-full accent-[hsl(var(--accent))]" aria-label={t("minScore")} />
          </label>
          <label className="flex items-center gap-2 text-sm"><Switch label={t("remoteOnly")} checked={f.remote} onChange={(v) => set("remote", v)} />{t("remoteOnly")}</label>
        </Card>
        <div className="flex items-center justify-between text-sm text-muted" aria-live="polite">
          <span data-testid="job-count">{list.data?.total ?? 0} {t("jobsFound")}</span>
          {filtered && <Button variant="ghost" size="sm" onClick={() => setF(EMPTY)}>{t("clearFilters")}</Button>}
        </div>
        {list.loading && !list.data && <Spinner label={t("loading")} />}
        {list.error && <ErrorBox message={list.error} onRetry={() => void list.reload()} retryLabel={t("retry")} />}
        {list.data && list.data.total === 0 && (filtered
          ? <Empty title={t("noMatchTitle")} body={t("noMatchBody")} action={<Button variant="outline" onClick={() => setF(EMPTY)}>{t("clearFilters")}</Button>} />
          : <Empty icon={<Radar className="h-10 w-10 text-accent" aria-hidden />} title={t("noJobsTitle")} body={t("noJobsBody")} action={<Button onClick={onRun} loading={running}>{t("runNow")}</Button>} />)}
        <ul className="space-y-2" data-testid="job-list">
          {(list.data?.items ?? []).map((j) => (
            <li key={j.id}>
              <button onClick={() => onSelect(j.id)} aria-current={selected === j.id ? "true" : undefined}
                className={cn("flex w-full items-center gap-3 rounded-xl border bg-panel p-3 text-start shadow-card transition hover:border-accent", selected === j.id ? "border-accent" : "border-line")}>
                <ScoreDial score={j.score} />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{j.title}</p>
                  <p className="truncate text-sm text-muted">{j.company || "—"} · {j.location || "—"}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    <Badge>{j.source}</Badge>
                    {j.work_mode && <Badge tone="accent">{t(j.work_mode as Key) ?? j.work_mode}</Badge>}
                    {j.application && <Badge tone="good">{t(`s_${j.application}` as Key)}</Badge>}
                    {j.warnings > 0 && <Badge tone="warn"><ShieldAlert className="h-3 w-3" aria-hidden />{j.warnings}</Badge>}
                    {j.live === "closed" && <Badge tone="bad">closed</Badge>}
                    {daysAgo(j.posted_at) !== null && <Badge>{daysAgo(j.posted_at)}d</Badge>}
                  </div>
                </div>
              </button>
            </li>
          ))}
        </ul>
      </section>
      <section aria-label="Job detail" className={cn("min-w-0", !selected && "hidden xl:block")}>
        {selected ? <JobPanel id={selected} onClose={() => onSelect(undefined)} onChanged={() => void list.reload()} />
          : <Empty icon={<Sparkles className="h-8 w-8 text-signal" aria-hidden />} title={t("nav_jobs")} body={t("selectJob")} />}
      </section>
    </div>
  );
}

const FACTORS: [string, Key][] = [["title", "f_title"], ["skills", "f_skills"], ["seniority", "f_seniority"], ["location", "f_location"], ["recency", "f_recency"], ["language", "f_language"]];

function JobPanel({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => void }) {
  const { t } = useT();
  const job = useAsync(() => api.get<JobDetail>(`/api/jobs/${encodeURIComponent(id)}`), [id]);
  const match = useAsync(() => api.get<{ match: Match }>(`/api/jobs/${encodeURIComponent(id)}/match`).catch(() => null), [id]);
  const [tailor, setTailor] = useState<TailorResult | null>(null);
  const [problems, setProblems] = useState<{ where: string; text: string; why: string }[] | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [live, setLive] = useState<string | null>(null);
  useEffect(() => { setTailor(null); setProblems(null); setErr(null); setLive(null); }, [id]);

  if (job.loading && !job.data) return <Spinner label={t("loading")} />;
  if (job.error || !job.data) return <ErrorBox message={job.error ?? "?"} onRetry={() => void job.reload()} retryLabel={t("retry")} />;
  const j = job.data;
  const warnings = Array.isArray(j.warnings) ? j.warnings : [];
  const doTailor = async () => {
    setBusy("tailor"); setErr(null); setProblems(null);
    try {
      setTailor(await api.post<TailorResult>(`/api/jobs/${encodeURIComponent(id)}/tailor`, {}));
      void job.reload();
    } catch (e) {
      const data = (e as { data?: { problems?: typeof problems } }).data;
      if (data?.problems) setProblems(data.problems); else setErr((e as Error).message);
    } finally { setBusy(""); }
  };
  const save = async () => { setBusy("save"); try { await api.post("/api/applications", { job_id: id }); void job.reload(); onChanged(); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); } };
  const verify = async () => { setBusy("verify"); try { const r = await api.post<{ state: string; reason: string }>(`/api/jobs/${encodeURIComponent(id)}/verify`); setLive(`${r.state}: ${r.reason}`); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); } };
  const hide = async () => { await api.post(`/api/jobs/${encodeURIComponent(id)}/hide`); onChanged(); onClose(); };
  const m = match.data?.match;

  return (
    <Card className="space-y-5 p-5" data-testid="job-panel">
      <div className="flex items-start gap-4">
        <ScoreDial score={j.score} size={68} />
        <div className="min-w-0 flex-1">
          <button className="mb-1 text-xs text-muted underline xl:hidden" onClick={onClose}>← {t("nav_jobs")}</button>
          <h2 className="font-display text-2xl leading-tight">{j.title}</h2>
          <p className="text-muted">{j.company} · {j.location} {j.salary && `· ${j.salary}`}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {j.url && <a className="inline-flex items-center gap-1 text-sm text-accent underline" href={j.url} target="_blank" rel="noreferrer noopener">{t("openPosting")}<ExternalLink className="h-3 w-3" aria-hidden /></a>}
            {Array.isArray(j.also_on) && j.also_on.length > 0 && <span className="text-xs text-muted">{t("alsoOn")}: {(j.also_on as { source: string }[]).map((a) => a.source).join(", ")}</span>}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => void doTailor()} loading={busy === "tailor"} data-testid="tailor-btn"><Sparkles className="h-4 w-4" aria-hidden />{busy === "tailor" ? t("tailoring") : t("tailor")}</Button>
        <Button variant="outline" onClick={() => void save()} loading={busy === "save"} disabled={!!j.application}>{j.application ? t("saved") : t("saveTracker")}</Button>
        <Button variant="outline" onClick={() => void verify()} loading={busy === "verify"}>{t("verify")}</Button>
        <Button variant="ghost" onClick={() => void hide()}><EyeOff className="h-4 w-4" aria-hidden />{t("hide")}</Button>
      </div>
      <p className="text-xs text-muted">{t("tailorHint")}</p>
      {live && <p role="status" className="text-sm">{live}</p>}
      {err && <ErrorBox message={err} />}
      {problems && (
        <div role="alert" className="rounded-xl border border-bad/40 p-4 text-sm" data-testid="fact-fail">
          <p className="font-semibold text-bad">{t("factFail")}</p>
          <ul className="mt-2 list-disc space-y-1 ps-5">{problems.slice(0, 8).map((p, i) => <li key={i}><b>{p.where}</b>: “{p.text}” — {p.why}</li>)}</ul>
        </div>
      )}
      {tailor && <TailorBox r={tailor} />}
      {warnings.length > 0 && (
        <div className="rounded-xl border border-warn/40 bg-warn/5 p-3 text-sm">
          <p className="flex items-center gap-1 font-medium text-warn"><ShieldAlert className="h-4 w-4" aria-hidden />{t("warnings")}</p>
          <ul className="ms-5 list-disc">{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
      <div>
        <h3 className="mb-2 font-semibold">{t("scoreBreakdown")}</h3>
        <dl className="space-y-2" data-testid="breakdown">
          {FACTORS.map(([k, label]) => {
            const b = j.breakdown?.[k];
            if (!b) return null;
            const pct = b.max ? (b.points / b.max) * 100 : 0;
            return (
              <div key={k}>
                <div className="flex justify-between text-sm"><dt>{t(label)}</dt><dd className="tabular-nums text-muted">{b.points}/{b.max}</dd></div>
                <div className="h-2 overflow-hidden rounded-full bg-line" aria-hidden><div className={cn("h-full rounded-full", pct >= 70 ? "bg-good" : pct >= 40 ? "bg-signal" : "bg-bad")} style={{ width: `${pct}%` }} /></div>
                <p className="text-xs text-muted">{b.reason}</p>
              </div>
            );
          })}
        </dl>
      </div>
      {m && (
        <div>
          <h3 className="mb-2 font-semibold">{t("matchPreview")}: <span className="tabular-nums">{m.match}/100</span></h3>
          <div className="flex flex-wrap gap-1.5">
            {m.rows.map((r) => (
              <Badge key={r.skill + r.kind} tone={r.status === "direct" ? "good" : r.status === "listed" ? "accent" : "bad"} title={r.evidence[0]?.text}>
                {r.skill} · {t(`st_${r.status}` as Key)}{r.kind === "preferred" ? ` · ${t("preferred")}` : ""}
              </Badge>
            ))}
          </div>
          <p className="mt-1 text-xs text-muted">{t("gapsNote")}</p>
        </div>
      )}
      {j.cv_versions.length > 0 && (
        <div>
          <h3 className="mb-1 font-semibold">{t("versionsForJob")}</h3>
          <ul className="text-sm">{j.cv_versions.map((v) => <li key={v.version}>v{v.version} · {v.at.slice(0, 10)} · {t("match")} {v.match} · {v.ats}</li>)}</ul>
        </div>
      )}
      <details>
        <summary className="cursor-pointer font-semibold">{t("description")}</summary>
        <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{j.description || "—"}</p>
      </details>
    </Card>
  );
}

function TailorBox({ r }: { r: TailorResult }) {
  const { t } = useT();
  const links: [string, Key][] = [["pdf", "cvPdf"], ["docx", "cvDocx"], ["report", "report"], ["diff", "diff"], ["cover", "cover"], ["outreach", "outreach"]];
  return (
    <div className="space-y-3 rounded-xl border border-good/40 bg-good/5 p-4" data-testid="tailor-result">
      <div className="flex flex-wrap gap-2">
        <Badge tone="good">✓ {t("factPass")}</Badge>
        <Badge tone={r.ats.ok ? "good" : "warn"}>{r.ats.ok ? t("atsOk") : t("atsWarn")}</Badge>
        <Badge tone="accent">v{r.version} · {t("match")} {r.match.match}/100</Badge>
      </div>
      <div>
        <p className="mb-1 text-sm font-medium">{t("downloads")}</p>
        <div className="flex flex-wrap gap-2">
          {links.filter(([k]) => r.files[k]).map(([k, label]) => (
            <a key={k} href={fileUrl(r.files[k])} className="inline-flex items-center gap-1 rounded-lg border border-line bg-panel px-3 py-1.5 text-sm hover:border-accent" download>{t(label)}</a>
          ))}
        </div>
        <p className="mt-1 flex items-center gap-1 text-xs text-muted"><Copy className="h-3 w-3" aria-hidden />{t("draftsNote")}</p>
      </div>
      <ul className="list-disc ps-5 text-xs text-muted">{r.changes.slice(0, 6).map((c) => <li key={c}>{c}</li>)}</ul>
    </div>
  );
}
