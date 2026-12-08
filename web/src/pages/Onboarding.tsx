import { useState } from "react";
import { Check, FileUp, Radar } from "lucide-react";
import { api, type Health, type SourceRow, type Suggestion } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { Badge, Button, Card, ErrorBox, Field, Input, Select, Switch } from "@/components/ui";
import { cn } from "@/lib/utils";

const FREE_DEFAULT = ["remotive", "arbeitnow", "himalayas", "jobicy"];

export default function Onboarding({ onDone }: { onDone: () => void }) {
  const { t, lang, setLang } = useT();
  const [step, setStep] = useState(0);
  const [sug, setSug] = useState<Suggestion | null>(null);
  const [titles, setTitles] = useState("");
  const [places, setPlaces] = useState("Remote");
  const [home, setHome] = useState("");
  const [modes, setModes] = useState<string[]>(["remote", "hybrid", "onsite"]);
  const [enabled, setEnabled] = useState<string[]>(FREE_DEFAULT);
  const [ai, setAi] = useState("none");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const sources = useAsync(() => api.get<SourceRow[]>("/api/sources"));
  const health = useAsync(() => api.get<Health>("/api/health"));
  const aiOk = (name: string) => health.data?.ai?.[name] ?? true;
  const askHome = !sug?.profile.location;
  const steps = [t("ob_step1"), t("ob_step2"), t("ob_step3"), t("ob_step4")];

  const upload = async (file: File) => {
    setBusy(true);
    setErr(null);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const r = await api.post<{ suggestion: Suggestion }>("/api/cv", fd);
      setSug(r.suggestion);
      setTitles(r.suggestion.config.search.titles.join(", "));
      setPlaces(r.suggestion.config.search.locations.map((l) => l.name).join(", "));
      setStep(1);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const finish = async () => {
    setBusy(true);
    setErr(null);
    const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
    try {
      await api.post("/api/onboarding", { titles: split(titles), locations: split(places), home: askHome ? home.trim() : "", work_modes: modes, sources: enabled.length ? enabled : ["demo"], llm_provider: ai });
      onDone();
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="radar-bg min-h-full px-4 py-10">
      <div className="mx-auto max-w-2xl">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Radar className="h-9 w-9 text-accent" aria-hidden />
            <div>
              <h1 className="font-display text-3xl">{t("ob_welcome")}</h1>
              <p className="text-sm text-muted">{t("ob_sub")}</p>
            </div>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setLang(lang === "ar" ? "en" : "ar")}>{t("language")}</Button>
        </div>
        <ol className="mb-6 grid grid-cols-4 gap-2" aria-label="Steps">
          {steps.map((s, i) => (
            <li key={s} aria-current={i === step ? "step" : undefined} className={cn("rounded-lg border px-3 py-2 text-xs", i === step ? "border-accent bg-accent-soft font-semibold" : i < step ? "border-good/40 text-good" : "border-line text-muted")}>
              <span className="tabular-nums">{i + 1}.</span> {s} {i < step && <Check className="inline h-3 w-3" aria-hidden />}
            </li>
          ))}
        </ol>
        <Card className="p-6">
          {err && <div className="mb-4"><ErrorBox message={err} /></div>}
          {step === 0 && (
            <div className="space-y-5">
              <p className="text-sm">{t("ob_cvBody")}</p>
              <label className={cn("flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed border-line p-8 text-center hover:border-accent", busy && "opacity-60")}>
                <FileUp className="h-8 w-8 text-accent" aria-hidden />
                <span className="font-medium">{t("uploadCv")}</span>
                <input data-testid="cv-input" type="file" accept=".pdf,.docx,.txt,.md" className="sr-only" disabled={busy} onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
              </label>
              <Button variant="ghost" onClick={() => { setTitles("Software Engineer"); setStep(1); }}>{t("ob_skipCv")}</Button>
            </div>
          )}
          {step === 1 && (
            <div className="space-y-4">
              {sug && (
                <div className="rounded-lg bg-accent-soft p-3 text-sm" data-testid="cv-found">
                  <p className="font-medium">{t("ob_found")}: {sug.profile.name || "—"}</p>
                  <p className="text-muted">{sug.profile.years_experience || "?"} {t("ob_years")} · {Object.keys(sug.skills).length} {t("ob_skills")} · {sug.profile.location || "—"}</p>
                  {sug.notes.map((n) => <p key={n} className="text-warn">{n}</p>)}
                </div>
              )}
              {askHome && (
                <Field id="ob-home" label={t("ob_home")} hint={t("ob_homeHint")}><Input id="ob-home" value={home} placeholder="Cairo, Egypt" onChange={(e) => setHome(e.target.value)} /></Field>
              )}
              <Field id="ob-titles" label={t("titles")} hint={t("commaHint")}><Input id="ob-titles" value={titles} onChange={(e) => setTitles(e.target.value)} /></Field>
              <Field id="ob-places" label={t("locations")} hint={t("commaHint")}><Input id="ob-places" value={places} onChange={(e) => setPlaces(e.target.value)} /></Field>
              <fieldset>
                <legend className="mb-1 text-sm font-medium">{t("workModes")}</legend>
                <div className="flex gap-2">
                  {(["remote", "hybrid", "onsite"] as const).map((m) => (
                    <button key={m} type="button" aria-pressed={modes.includes(m)} onClick={() => setModes(modes.includes(m) ? modes.filter((x) => x !== m) : [...modes, m])}
                      className={cn("rounded-full border px-3 py-1 text-sm", modes.includes(m) ? "border-accent bg-accent text-accent-fg" : "border-line")}>{t(m)}</button>
                  ))}
                </div>
              </fieldset>
            </div>
          )}
          {step === 2 && (
            <ul className="divide-y divide-line" aria-label={t("sources")}>
              {(sources.data ?? []).filter((s) => s.name !== "demo").map((s) => (
                <li key={s.name} className="flex items-center justify-between gap-3 py-3">
                  <div>
                    <p className="text-sm font-medium">{s.name} <Badge tone={s.free && !s.needs.length ? "good" : s.free ? "accent" : "warn"}>{s.free && !s.needs.length ? t("free") : s.free ? t("needsKey") : t("paid")}</Badge></p>
                    <p className="text-xs text-muted">{s.description}{s.needs.length ? ` · .env: ${s.needs.join(", ")}` : ""}</p>
                  </div>
                  <Switch label={s.name} checked={enabled.includes(s.name)} onChange={(v) => setEnabled(v ? [...enabled, s.name] : enabled.filter((x) => x !== s.name))} />
                </li>
              ))}
            </ul>
          )}
          {step === 3 && (
            <div className="space-y-4">
              <Field id="ob-ai" label={t("ob_ai")}>
                <Select id="ob-ai" value={ai} onChange={(e) => setAi(e.target.value)} className="w-full">
                  <option value="none">{t("ai_none")}</option>
                  <option value="claude-cli" disabled={!aiOk("claude-cli")}>{t("ai_cli")}{aiOk("claude-cli") ? "" : ` (${t("ai_missing")})`}</option>
                  <option value="anthropic" disabled={!aiOk("anthropic")}>{t("ai_api")}{aiOk("anthropic") ? "" : ` (${t("ai_missing")})`}</option>
                </Select>
              </Field>
              <p className="flex items-center gap-2 rounded-lg bg-accent-soft p-3 text-sm"><Check className="h-4 w-4 text-good" aria-hidden />{t("dryRun")}</p>
            </div>
          )}
          <div className="mt-6 flex justify-between">
            <Button variant="ghost" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>{t("back")}</Button>
            {step > 0 && step < 3 && <Button onClick={() => setStep(step + 1)} data-testid="ob-next">{t("next")}</Button>}
            {step === 3 && <Button onClick={() => void finish()} loading={busy} data-testid="ob-finish">{t("finish")}</Button>}
          </div>
        </Card>
      </div>
    </div>
  );
}
