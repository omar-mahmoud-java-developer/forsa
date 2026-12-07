import { useEffect, useState } from "react";
import { ExternalLink, Mail, Megaphone } from "lucide-react";
import { api, type Post, type PostsResp } from "@/lib/api";
import { useT, type Key } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { fileUrl } from "@/lib/utils";
import { Badge, Button, Card, Empty, ErrorBox, Field, Input, ScoreDial, Spinner, Textarea } from "@/components/ui";

export default function Posts() {
  const { t } = useT();
  const d = useAsync(() => api.get<PostsResp>("/api/posts"));
  const [text, setText] = useState("");
  const [author, setAuthor] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true); setErr(null);
    try { await api.post("/api/posts", { text, author }); setText(""); setAuthor(""); void d.reload(); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  if (d.loading && !d.data) return <Spinner label={t("loading")} />;
  if (d.error) return <ErrorBox message={d.error} onRetry={() => void d.reload()} retryLabel={t("retry")} />;
  const r = d.data!;
  return (
    <div className="space-y-4">
      <div><h1 className="font-display text-2xl">{t("posts")}</h1><p className="text-sm text-muted">{t("postsHint")}</p></div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-3" data-testid="post-list">
          {!r.can_send && <p className="rounded-lg border border-line bg-panel p-3 text-sm" role="note">{t("sendOff")}</p>}
          {err && <ErrorBox message={err} />}
          {r.items.length === 0 && <Empty icon={<Megaphone className="h-8 w-8 text-accent" aria-hidden />} title={t("noPostsTitle")} body={t("noPostsBody")} />}
          {r.items.map((p) => <PostCard key={p.id} p={p} canSend={r.can_send} onChange={() => void d.reload()} />)}
        </div>
        <div className="space-y-3">
          <Card className="space-y-2 p-4">
            <h2 className="font-semibold">{t("addPost")}</h2>
            <Field id="post-text" label={t("postText")}><Textarea id="post-text" rows={6} value={text} onChange={(e) => setText(e.target.value)} className="font-sans" /></Field>
            <Field id="post-author" label={t("postAuthor")}><Input id="post-author" value={author} onChange={(e) => setAuthor(e.target.value)} /></Field>
            <Button onClick={() => void add()} loading={busy} disabled={text.trim().length < 20} data-testid="post-add">{t("add")}</Button>
          </Card>
          <Card className="space-y-1 p-4 text-sm">
            <p>{t("todaySent")}: <b className="tabular-nums">{r.sent_today}/{r.max_per_day}</b></p>
            <h2 className="pt-2 font-semibold">{t("audit")}</h2>
            <ul className="text-muted">{Object.entries(r.audit.reasons).map(([k, v]) => <li key={k}><span className="tabular-nums">{v}</span> · {k}</li>)}</ul>
          </Card>
        </div>
      </div>
    </div>
  );
}

function PostCard({ p, canSend, onChange }: { p: Post; canSend: boolean; onChange: () => void }) {
  const { t } = useT();
  const [email, setEmail] = useState(p.email ?? "");
  useEffect(() => setEmail(p.email ?? ""), [p.email]);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const act = async (what: string, fn: () => Promise<unknown>) => {
    setBusy(what); setErr(null); setMsg(null);
    try { await fn(); onChange(); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };
  const tone = p.status === "sent" ? "good" : p.status === "drafted" ? "accent" : p.status === "skipped" ? "neutral" : "warn";
  return (
    <Card className="space-y-3 p-4" data-testid="post-card">
      <div className="flex items-start gap-3">
        <ScoreDial score={p.score} size={48} />
        <div className="min-w-0 flex-1">
          <p className="font-medium">{p.author || "—"} <Badge tone={tone}>{t(`st_${p.status}` as Key)}</Badge> <Badge>{p.source}</Badge></p>
          <p className="flex flex-wrap items-center gap-2 text-sm text-muted"><Mail className="h-3.5 w-3.5" aria-hidden />{p.emails.join(", ") || "—"}
            {p.url && <a className="inline-flex items-center gap-1 text-accent underline" href={p.url} target="_blank" rel="noreferrer noopener">{t("openPosting")}<ExternalLink className="h-3 w-3" aria-hidden /></a>}</p>
          {p.reason && <p className="text-sm text-muted">{p.reason}</p>}
        </div>
      </div>
      <details><summary className="cursor-pointer text-sm">{t("description")}</summary><p className="mt-1 whitespace-pre-wrap text-sm">{p.text}</p></details>
      {p.status === "sent" && <p className="text-sm text-good">{t("sentTo")} {p.sent_to} · {p.sent_at?.slice(0, 16).replace("T", " ")}</p>}
      {p.status === "drafted" && (
        <div className="space-y-2">
          <label htmlFor={`em-${p.id}`} className="text-sm font-medium">{t("editEmail")} → {p.email_meta?.to}</label>
          <Textarea id={`em-${p.id}`} rows={9} value={email} onChange={(e) => setEmail(e.target.value)} className="font-sans" data-testid="post-email" />
          <div className="flex flex-wrap items-center gap-2">
            {p.email_meta && <a className="text-sm text-accent underline" href={fileUrl(p.email_meta.cv_pdf)} download>{t("attached")} (PDF)</a>}
            <Button size="sm" variant="outline" loading={busy === "save"} onClick={() => void act("save", () => api.put(`/api/posts/${encodeURIComponent(p.id)}/email`, { text: email }).then(() => setMsg(t("savedOk"))))}>{t("saveEmail")}</Button>
            <Button size="sm" disabled={!canSend} loading={busy === "send"} onClick={() => void act("send", () => api.post(`/api/posts/${encodeURIComponent(p.id)}/send`))} data-testid="post-send">{busy === "send" ? t("sending") : t("send")}</Button>
          </div>
          <p className="text-xs text-muted">{t("sendNote")}</p>
        </div>
      )}
      {(p.status === "new" || p.status === "skipped") && p.emails.length > 0 && (
        <Button size="sm" loading={busy === "draft"} onClick={() => void act("draft", () => api.post(`/api/posts/${encodeURIComponent(p.id)}/draft`))} data-testid="post-draft">{busy === "draft" ? t("drafting") : t("draft")}</Button>
      )}
      {p.status !== "sent" && p.status !== "skipped" && <Button size="sm" variant="ghost" onClick={() => void act("skip", () => api.post(`/api/posts/${encodeURIComponent(p.id)}/skip`))}>{t("skip")}</Button>}
      <div aria-live="polite">{msg && <p className="text-sm text-good">{msg}</p>}</div>
      {err && <ErrorBox message={err} />}
    </Card>
  );
}
