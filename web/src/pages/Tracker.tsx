import { useState } from "react";
import { ExternalLink, Plus, Trash2 } from "lucide-react";
import { api, type Application, type Stats } from "@/lib/api";
import { useT, type Key } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { cn } from "@/lib/utils";
import { Button, Card, ErrorBox, Input, Select, Spinner } from "@/components/ui";

export default function Tracker() {
  const { t } = useT();
  const apps = useAsync(() => api.get<{ statuses: string[]; items: Application[] }>("/api/applications"));
  const stats = useAsync(() => api.get<Stats>("/api/stats"));
  const [drag, setDrag] = useState<string | null>(null);
  const [url, setUrl] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const move = async (key: string, status: string) => {
    const prev = apps.data;
    if (prev) apps.setData({ ...prev, items: prev.items.map((a) => (a.key === key ? { ...a, status } : a)) });
    try { await api.patch(`/api/applications/${encodeURIComponent(key)}`, { status }); void stats.reload(); }
    catch (e) { setErr((e as Error).message); void apps.reload(); }
  };
  const remove = async (key: string) => { await api.del(`/api/applications/${encodeURIComponent(key)}`); void apps.reload(); void stats.reload(); };
  const add = async () => {
    setBusy(true); setErr(null);
    try { await api.post("/api/jobs", { url, save: true }); setUrl(""); void apps.reload(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  if (apps.loading && !apps.data) return <Spinner label={t("loading")} />;
  if (apps.error) return <ErrorBox message={apps.error} onRetry={() => void apps.reload()} retryLabel={t("retry")} />;
  const s = stats.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl">{t("tracker")}</h1>
          <p className="text-sm text-muted">{t("trackerHint")}</p>
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void add(); }}>
          <Input aria-label={t("addUrl")} placeholder={t("addUrl")} value={url} onChange={(e) => setUrl(e.target.value)} className="w-72" type="url" required />
          <Button loading={busy}><Plus className="h-4 w-4" aria-hidden />{t("add")}</Button>
        </form>
      </div>
      {s && (
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4" data-testid="stats">
          {[[t("sent"), s.applied_total], [t("replyRate"), `${s.reply_rate}%`], [t("interviewRate"), `${s.interview_rate}%`], [t("nav_cvs"), s.cv_versions]].map(([k, v]) => (
            <Card key={String(k)} className="p-3"><p className="text-xs text-muted">{k}</p><p className="text-2xl font-semibold tabular-nums">{v}</p></Card>
          ))}
        </div>
      )}
      {err && <ErrorBox message={err} />}
      <div className="grid gap-3 overflow-x-auto pb-2 md:grid-cols-4 xl:grid-cols-7" data-testid="kanban">
        {apps.data!.statuses.map((st) => {
          const items = apps.data!.items.filter((a) => a.status === st);
          return (
            <section key={st} aria-label={t(`s_${st}` as Key)} onDragOver={(e) => e.preventDefault()} onDrop={() => drag && void move(drag, st)}
              className={cn("min-h-40 rounded-xl border border-line bg-panel/60 p-2", drag && "border-dashed")}>
              <h2 className="mb-2 flex justify-between px-1 text-sm font-semibold">{t(`s_${st}` as Key)}<span className="text-muted tabular-nums">{items.length}</span></h2>
              {items.length === 0 && <p className="px-1 py-4 text-center text-xs text-muted">{t("emptyColumn")}</p>}
              <ul className="space-y-2">
                {items.map((a) => (
                  <li key={a.key} draggable onDragStart={() => setDrag(a.key)} onDragEnd={() => setDrag(null)} className="cursor-grab rounded-lg border border-line bg-panel p-2 text-sm shadow-card" data-testid="kanban-card">
                    <p className="font-medium leading-snug">{a.title}</p>
                    <p className="text-xs text-muted">{a.company} · {a.updated.slice(0, 10)}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-1">
                      <Select aria-label={`${t("moveTo")}: ${a.title}`} value={a.status} onChange={(e) => void move(a.key, e.target.value)} className="h-8 w-full min-w-0 text-xs">
                        {apps.data!.statuses.map((x) => <option key={x} value={x}>{t(`s_${x}` as Key)}</option>)}
                      </Select>
                      {a.url && <a href={a.url} target="_blank" rel="noreferrer noopener" aria-label="open" className="p-1 text-muted hover:text-accent"><ExternalLink className="h-3.5 w-3.5" /></a>}
                      <button aria-label={`delete ${a.title}`} onClick={() => void remove(a.key)} className="p-1 text-muted hover:text-bad"><Trash2 className="h-3.5 w-3.5" /></button>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}
