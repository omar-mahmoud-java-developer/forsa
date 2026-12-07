import { CheckCircle2, XCircle } from "lucide-react";
import { api, type SourceRow } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { Badge, Card, ErrorBox, Spinner } from "@/components/ui";

type Run = { id: number; at: string; dry_run: number; summary: { new_jobs?: number; scored?: number; steps?: string[] } };

export default function Sources({ runKey }: { runKey: string }) {
  const { t } = useT();
  const src = useAsync(() => api.get<SourceRow[]>("/api/sources"), [runKey]);
  const runs = useAsync(() => api.get<{ runs: Run[] }>("/api/runs"), [runKey]);
  if (src.loading && !src.data) return <Spinner label={t("loading")} />;
  if (src.error) return <ErrorBox message={src.error} onRetry={() => void src.reload()} retryLabel={t("retry")} />;
  const rows = [...src.data!].sort((a, b) => Number(b.enabled) - Number(a.enabled));
  return (
    <div className="space-y-4">
      <div><h1 className="font-display text-2xl">{t("sources")}</h1><p className="text-sm text-muted">{t("sourcesHint")}</p></div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3" data-testid="sources">
        {rows.map((s) => (
          <Card key={s.name} className="space-y-2 p-4">
            <div className="flex items-center justify-between">
              <p className="font-semibold">{s.name}</p>
              <div className="flex gap-1">
                <Badge tone={s.free && !s.needs.length ? "good" : s.free ? "accent" : "warn"}>{s.free && !s.needs.length ? t("free") : s.free ? t("needsKey") : t("paid")}</Badge>
                <Badge tone={s.enabled ? "accent" : "neutral"}>{s.enabled ? t("enabled") : t("disabled")}</Badge>
              </div>
            </div>
            <p className="text-sm text-muted">{s.description}</p>
            {s.needs.length > 0 && <p className="text-xs">.env: <code>{s.needs.join(", ")}</code> · {s.key_set ? <span className="text-good">{t("keySet")}</span> : <span className="text-warn">{t("keyMissing")}</span>}</p>}
            {s.quota && <p className="text-xs">{t("quota")}: {s.quota.used}/{s.quota.limit} {s.quota.unit}</p>}
            <div className="border-t border-line pt-2 text-xs">
              <p className="text-muted">{t("lastResult")}:</p>
              {!s.last ? <p>{t("never")}</p> : s.last.ok ? (
                <p className="flex items-center gap-1 text-good"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden />{t("ok")} · {s.last.jobs} · {s.last.secs}s · {s.last.at.slice(0, 16).replace("T", " ")}</p>
              ) : (
                <div className="text-bad"><p className="flex items-center gap-1"><XCircle className="h-3.5 w-3.5" aria-hidden />{t("failed")} ({s.last.fails_in_row}×): {s.last.error}</p>{s.last.fix && <p className="text-ink">{t("fix")}: {s.last.fix}</p>}</div>
              )}
            </div>
            {s.terms && <p className="text-xs text-muted">{s.terms}</p>}
          </Card>
        ))}
      </div>
      <Card className="p-4">
        <h2 className="mb-2 font-semibold">{t("runs")}</h2>
        <ul className="space-y-2 text-sm">
          {(runs.data?.runs ?? []).slice(0, 10).map((r) => (
            <li key={r.id} className="border-t border-line pt-2">
              <p className="tabular-nums">{r.at.replace("T", " ").slice(0, 16)} · +{r.summary.new_jobs ?? 0} {t("newJobs")} {r.dry_run ? <Badge>dry run</Badge> : null}</p>
              <ul className="text-xs text-muted">{(r.summary.steps ?? []).filter((s) => /FAILED|dedupe|jobs$/.test(s)).slice(0, 8).map((s) => <li key={s} className={s.includes("FAILED") ? "text-bad" : ""}>{s}</li>)}</ul>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
