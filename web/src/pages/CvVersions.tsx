import { FileText } from "lucide-react";
import { api, type CvVersion } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { fileUrl } from "@/lib/utils";
import { Badge, Card, Empty, ErrorBox, Spinner, Switch } from "@/components/ui";

export default function CvVersions() {
  const { t } = useT();
  const v = useAsync(() => api.get<CvVersion[]>("/api/cv-versions"));
  const toggle = async (x: CvVersion) => {
    await api.post(`/api/cv-versions/${encodeURIComponent(x.job_id)}/${x.version}/sent?sent=${!x.sent}`);
    void v.reload();
  };
  if (v.loading && !v.data) return <Spinner label={t("loading")} />;
  if (v.error) return <ErrorBox message={v.error} onRetry={() => void v.reload()} retryLabel={t("retry")} />;
  return (
    <div className="space-y-4">
      <div><h1 className="font-display text-2xl">{t("cvs")}</h1><p className="text-sm text-muted">{t("cvsHint")}</p></div>
      {v.data!.length === 0 ? <Empty icon={<FileText className="h-8 w-8 text-accent" aria-hidden />} title={t("noCvsTitle")} body={t("noCvsBody")} /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm" data-testid="cv-table">
            <thead className="text-start text-muted"><tr>{[t("job"), t("version"), t("date"), t("match"), t("ats"), t("files"), t("markSent")].map((h) => <th key={h} scope="col" className="p-3 text-start font-medium">{h}</th>)}</tr></thead>
            <tbody>
              {v.data!.map((x) => (
                <tr key={`${x.job_id}-${x.version}`} className="border-t border-line">
                  <td className="p-3"><a className="underline" href={`#/jobs/${encodeURIComponent(x.job_id)}`}>{x.title ?? x.job_id}</a><div className="text-xs text-muted">{x.company}</div></td>
                  <td className="p-3 tabular-nums">v{x.version}</td>
                  <td className="p-3 tabular-nums">{x.at.slice(0, 10)}</td>
                  <td className="p-3 tabular-nums">{x.match}</td>
                  <td className="p-3"><Badge tone={x.ats === "pass" ? "good" : "warn"}>{x.ats}</Badge></td>
                  <td className="p-3"><div className="flex flex-wrap gap-1">{(x.files ?? []).filter((f) => /\.(pdf|docx|md)$/.test(f)).map((f) => <a key={f} className="text-accent underline" href={fileUrl(`${x.folder}/${f}`)} download>{f.split(".").pop()?.toUpperCase()} {f.includes("match") ? "report" : f.includes("cover") ? "letter" : ""}</a>)}</div></td>
                  <td className="p-3"><Switch label={`${t("markSent")} v${x.version}`} checked={!!x.sent} onChange={() => void toggle(x)} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
