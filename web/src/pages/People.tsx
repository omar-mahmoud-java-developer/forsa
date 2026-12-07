import { useState } from "react";
import { Copy, ExternalLink, Users } from "lucide-react";
import { api, type Person } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { Badge, Button, Card, Empty, ErrorBox, Spinner, Switch } from "@/components/ui";

export default function People() {
  const { t } = useT();
  const d = useAsync(() => api.get<Person[]>("/api/people"));
  const [copied, setCopied] = useState<string | null>(null);
  const copy = async (p: Person) => {
    try { await navigator.clipboard.writeText(p.message); setCopied(p.username); } catch { setCopied(null); }
  };
  const mark = async (p: Person, v: boolean) => { await api.post(`/api/people/${encodeURIComponent(p.username)}/contacted`, { contacted: v }); void d.reload(); };
  if (d.loading && !d.data) return <Spinner label={t("loading")} />;
  if (d.error) return <ErrorBox message={d.error} onRetry={() => void d.reload()} retryLabel={t("retry")} />;
  return (
    <div className="space-y-4">
      <div><h1 className="font-display text-2xl">{t("people")}</h1><p className="text-sm text-muted">{t("peopleHint")}</p></div>
      {d.data!.length === 0 && <Empty icon={<Users className="h-8 w-8 text-accent" aria-hidden />} title={t("noPeopleTitle")} body={t("noPeopleBody")} />}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3" data-testid="people">
        {d.data!.map((p) => (
          <Card key={p.username} className="space-y-2 p-4">
            <div className="flex items-start justify-between gap-2">
              <div><p className="font-semibold">{p.name || "—"}</p><Badge tone={p.kind === "hiring team" ? "good" : p.kind === "post author" ? "accent" : "neutral"}>{p.kind}</Badge></div>
              {p.url && p.url.startsWith("https://") && <a href={p.url} target="_blank" rel="noreferrer noopener" aria-label={p.name} className="text-muted hover:text-accent"><ExternalLink className="h-4 w-4" /></a>}
            </div>
            <p className="text-sm text-muted">{t("why")}: {p.why}</p>
            <p className="rounded-lg border border-line bg-bg p-2 text-sm" dir="ltr">{p.message}</p>
            <div className="flex items-center justify-between">
              <Button size="sm" variant="outline" onClick={() => void copy(p)}><Copy className="h-3.5 w-3.5" aria-hidden />{copied === p.username ? t("copied") : t("copy")}</Button>
              <label className="flex items-center gap-2 text-sm"><Switch label={`${t("contacted")}: ${p.name}`} checked={!!p.contacted} onChange={(v) => void mark(p, v)} />{t("contacted")}</label>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
