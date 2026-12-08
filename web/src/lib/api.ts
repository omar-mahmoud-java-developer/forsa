// Thin client for the local Forsa API. Every change sends `X-Forsa: 1` (the server refuses changes without it,
// so other websites cannot drive your dashboard).

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(status: number, message: string, data: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, headers: { Accept: "application/json" } };
  if (method !== "GET") (init.headers as Record<string, string>)["X-Forsa"] = "1";
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch {
    throw new ApiError(0, "The Forsa server is not reachable. Is `forsa serve` running?", null);
  }
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
  if (!res.ok) {
    const detail = (data as { detail?: unknown })?.detail;
    const msg = typeof detail === "string" ? detail : `Request failed (HTTP ${res.status})`;
    throw new ApiError(res.status, msg, data);
  }
  return data as T;
}

export const api = {
  get: <T>(p: string) => call<T>("GET", p),
  post: <T>(p: string, b?: unknown) => call<T>("POST", p, b ?? {}),
  put: <T>(p: string, b?: unknown) => call<T>("PUT", p, b),
  patch: <T>(p: string, b?: unknown) => call<T>("PATCH", p, b),
  del: <T>(p: string) => call<T>("DELETE", p),
};

export type RunState = { state: "idle" | "running" | "done" | "failed"; started: string | null; finished: string | null; summary: { new_jobs: number; scored: number; steps: string[] } | null; error: string | null };
export type Health = { version: string; set_up: boolean; has_cv: boolean; dry_run: boolean; run: RunState; ai?: Record<string, boolean> };
export type JobLight = {
  id: string; source: string; title: string; company: string; location: string; url: string; score: number;
  tier: "best" | "stretch" | "skip"; why: string; work_mode: string; posted_at: string; first_seen: string;
  salary: string; easy_apply: boolean; live: string; warnings: number; also_on: string[]; application: string | null;
};
export type Factor = { points: number; max: number; reason: string };
export type CvVersion = { id: number; job_id: string; version: number; at: string; folder: string; match: number; factuality: string; ats: string; sent: number; title?: string; company?: string; files?: string[] };
export type Application = { key: string; company: string; title: string; status: string; source: string; job_id: string; created: string; updated: string; notes?: string | null; url?: string | null };
export type JobDetail = JobLight & {
  description: string; breakdown: Record<string, Factor>; skills_have: string[]; skills_missing: string[];
  warnings: string[] | number; also_on: { source: string; url: string }[] | string[]; judge: { fit: string; reason: string } | null;
  application: Application | null; cv_versions: CvVersion[];
};
export type MatchRow = { skill: string; kind: "required" | "preferred"; status: "direct" | "listed" | "gap"; evidence: { where: string; text: string }[] };
export type Match = { match: number; required_covered: number; required_total: number; preferred_covered: number; preferred_total: number; rows: MatchRow[]; gaps: string[]; surface: string[]; years_required: number | null };
export type TailorResult = { version: number; match: Match; changes: string[]; ats: { ok: boolean; checks: Record<string, boolean>; keywords_found: string[]; keywords_missing: string[]; pages: number }; factuality: string; files: Record<string, string> };
export type SourceRow = { name: string; description: string; free: boolean; needs: string[]; homepage: string; terms: string; enabled: boolean; key_set: boolean; quota: { used: number; limit: number; unit: string } | null; last: { at: string; ok: number; jobs: number; error: string; fix: string; secs: number; fails_in_row: number } | null };
export type Suggestion = { profile: Record<string, string>; skills: Record<string, number>; config: { search: { titles: string[]; keywords: string[]; locations: { name: string }[]; work_modes: string[]; seniority: { min_years: number; max_years: number } } }; summary: string; notes: string[] };
export type Stats = { funnel: Record<string, number>; applied_total: number; interview_rate: number; reply_rate: number; by: Record<string, Record<string, { applied: number; replied: number; interviews: number; interview_rate: number }>>; jobs_total: number; cv_versions: number; new_jobs_last_runs: { at: string; new: number }[] };
export type Post = { id: string; source: string; author: string; author_url: string; url: string; text: string; emails: string[]; score: number; status: "new" | "drafted" | "sent" | "skipped"; reason: string | null; draft_folder: string | null; sent_at: string | null; sent_to: string | null; email?: string; email_meta?: { to: string; subject: string; cv_pdf: string; match: number; written_by: string } };
export type PostsResp = { items: Post[]; audit: { total: number; draftable: number; reasons: Record<string, number> }; can_send: boolean; sent_today: number; max_per_day: number };
export type Person = { username: string; name: string; headline: string; kind: string; why: string; url: string | null; contacted: number; message: string };
export type FollowUp = Application & { draft: string };
