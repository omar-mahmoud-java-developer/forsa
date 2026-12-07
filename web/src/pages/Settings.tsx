import { useEffect, useState } from "react";
import { FileUp, Lock } from "lucide-react";
import { api, type Suggestion } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { Badge, Button, Card, ErrorBox, Field, Input, Spinner, Textarea } from "@/components/ui";

type Cfg = { safety: Record<string, unknown>; search: { titles: string[]; locations: ({ name: string } | string)[]; work_modes: string[] }; scoring: { weights: Record<string, number> } };
type CvInfo = { cv: { contact: Record<string, string>; skills: string[]; experience: { title: string; company: string; start: string; end: string }[] }; suggestion: Suggestion };

export default function SettingsPage() {
  const { t } = useT();
  const s = useAsync(() => api.get<{ config: Cfg; profile_md: string }>("/api/settings"));
  const cv = useAsync(() => api.get<CvInfo>("/api/cv").catch(() => null));
  const [titles, setTitles] = useState("");
  const [places, setPlaces] = useState("");
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [prof, setProf] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState("");
  useEffect(() => {
    if (!s.data) return;
    const c = s.data.config;
    setTitles(c.search.titles.join(", "));
    setPlaces(c.search.locations.map((l) => (typeof l === "string" ? l : l.name)).join(", "));
    setWeights(c.scoring.weights);
    setProf(s.data.profile_md);
  }, [s.data]);

  const split = (x: string) => x.split(",").map((v) => v.trim()).filter(Boolean);
  const saveSearch = async () => {
    setBusy("search"); setErr(null); setMsg(null);
    const c = s.data!.config;
    try {
      await api.put("/api/settings", { config: { search: { ...c.search, titles: split(titles), locations: split(places).map((name) => ({ name })) }, scoring: { ...c.scoring, weights } } });
      setMsg(t("savedOk")); void s.reload();
    } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };
  const saveProfile = async () => {
    setBusy("prof"); setErr(null); setMsg(null);
    try { await api.put("/api/settings", { profile_md: prof }); setMsg(t("savedOk")); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };
  const upload = async (f: File) => {
    setBusy("cv"); setErr(null);
    const fd = new FormData(); fd.append("file", f);
    try { await api.post("/api/cv", fd); void cv.reload(); setMsg(t("savedOk")); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };

  if (s.loading && !s.data) return <Spinner label={t("loading")} />;
  if (s.error) return <ErrorBox message={s.error} onRetry={() => void s.reload()} retryLabel={t("retry")} />;
  const safety = s.data!.config.safety;
  return (
    <div className="space-y-4">
      <h1 className="font-display text-2xl">{t("settings")}</h1>
      <div aria-live="polite">{msg && <p className="text-sm text-good">{msg}</p>}</div>
      {err && <ErrorBox message={err} />}
      <div className="grid gap-4 xl:grid-cols-2">
        <Card className="space-y-3 p-5">
          <h2 className="font-semibold">{t("yourCv")}</h2>
          {cv.data ? (
            <div className="text-sm" data-testid="cv-summary">
              <p className="font-medium">{cv.data.cv.contact.name} · {cv.data.suggestion.profile.years_experience} {t("ob_years")}</p>
              <ul className="mt-1 text-muted">{cv.data.cv.experience.slice(0, 4).map((e) => <li key={e.title + e.company}>{e.title} · {e.company} · {e.start}–{e.end}</li>)}</ul>
              <div className="mt-2 flex flex-wrap gap-1">{cv.data.cv.skills.slice(0, 24).map((k) => <Badge key={k}>{k}</Badge>)}</div>
            </div>
          ) : <p className="text-sm text-muted">—</p>}
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm hover:border-accent">
            <FileUp className="h-4 w-4" aria-hidden />{busy === "cv" ? t("loading") : cv.data ? t("reparse") : t("uploadCv")}
            <input type="file" accept=".pdf,.docx,.txt,.md" className="sr-only" onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
          </label>
        </Card>
        <Card className="space-y-3 p-5">
          <h2 className="font-semibold">{t("searchSettings")}</h2>
          <Field id="st-titles" label={t("titles")} hint={t("commaHint")}><Input id="st-titles" value={titles} onChange={(e) => setTitles(e.target.value)} /></Field>
          <Field id="st-places" label={t("locations")} hint={t("commaHint")}><Input id="st-places" value={places} onChange={(e) => setPlaces(e.target.value)} /></Field>
          <fieldset>
            <legend className="text-sm font-medium">{t("weights")}</legend>
            <div className="mt-1 grid grid-cols-2 gap-2">
              {Object.entries(weights).map(([k, v]) => (
                <label key={k} className="flex items-center gap-2 text-sm"><span className="w-20">{k}</span>
                  <input type="number" min={0} max={100} value={v} onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })} className="h-8 w-20 rounded border border-line bg-panel px-2" /></label>
              ))}
            </div>
          </fieldset>
          <Button onClick={() => void saveSearch()} loading={busy === "search"}>{t("save")}</Button>
        </Card>
        <Card className="space-y-3 p-5 xl:col-span-2">
          <Field id="st-profile" label={t("profileFile")}><Textarea id="st-profile" rows={14} value={prof} onChange={(e) => setProf(e.target.value)} /></Field>
          <Button onClick={() => void saveProfile()} loading={busy === "prof"}>{t("save")}</Button>
        </Card>
        <Card className="space-y-2 p-5 xl:col-span-2">
          <h2 className="flex items-center gap-2 font-semibold"><Lock className="h-4 w-4" aria-hidden />{t("safety")}</h2>
          <p className="text-sm text-muted">{t("safetyHint")}</p>
          <div className="flex flex-wrap gap-2">{Object.entries(safety).map(([k, v]) => <Badge key={k} tone={v === true && k !== "dry_run" ? "warn" : "neutral"}>{k}: {String(v)}</Badge>)}</div>
        </Card>
      </div>
    </div>
  );
}
