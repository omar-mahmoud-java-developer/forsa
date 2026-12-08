# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""REST API for the dashboard (`forsa serve`). Local, single-user.

Security model: binds to 127.0.0.1 by default; Host header must be a local name (blocks DNS rebinding); every
request that changes something must carry the `X-Forsa: 1` header (a cross-site form cannot set it, so other
websites cannot drive this API); safety.* settings are read-only here; files are served only from output/."""

from __future__ import annotations

import copy
import datetime as dt
import json
import logging
import os
import shutil
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__, onboarding, stats
from . import config as cfgmod
from . import profile as profmod
from .paths import project_root, resolve
from .providers import base as pbase
from .providers import load_builtins, loader
from .store import STATUSES, Store

log = logging.getLogger("forsa.api")
load_builtins()
WEB_DIST = Path(os.environ.get("FORSA_WEB_DIST") or Path(__file__).parent / "web")
EDITABLE = {"search", "scoring", "sources", "llm", "tracker", "language", "schedule", "notify"}
_RUN: dict[str, Any] = {"state": "idle", "started": None, "finished": None, "summary": None, "error": None}
_RUN_LOCK = threading.Lock()


class Onboard(BaseModel):
    titles: list[str] = []
    locations: list[str] = []
    work_modes: list[str] = ["remote", "hybrid", "onsite"]
    sources: list[str] = []
    llm_provider: str = "none"
    home: str = ""
    force: bool = False


class SettingsPatch(BaseModel):
    config: dict[str, Any] | None = None
    profile_md: str | None = None


class AddJob(BaseModel):
    url: str = ""
    text: str = ""
    title: str = ""
    company: str = ""
    location: str = ""
    save: bool = True


class TailorBody(BaseModel):
    rephrase: bool = False
    cover_letter: bool = True


class AddPost(BaseModel):
    text: str
    author: str = ""
    url: str = ""


class EmailEdit(BaseModel):
    text: str


class Contacted(BaseModel):
    contacted: bool = True


class SaveApp(BaseModel):
    job_id: str = ""
    company: str = ""
    title: str = ""
    status: str = "saved"


class MoveApp(BaseModel):
    status: str
    notes: str | None = None


def create_app(root: Path | None = None) -> FastAPI:
    app = FastAPI(title="Forsa", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.root = root
    hosts = ["localhost", "127.0.0.1", "[::1]", "testserver"] + [
        h.strip() for h in os.environ.get("FORSA_ALLOWED_HOSTS", "").split(",") if h.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith("/api/") \
                and request.headers.get("x-forsa") != "1":
            return JSONResponse({"detail": "missing X-Forsa header"}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    def get_root() -> Path:
        return app.state.root or project_root()

    def get_store(r: Path = Depends(get_root)):
        cfg = _cfg_or_none(r)
        data = resolve(r, cfg["paths"]["data_dir"] if cfg else "data")
        s = Store(data / "forsa.sqlite")
        try:
            yield s
        finally:
            s.close()

    def need_cfg(r: Path) -> dict:
        cfg = _cfg_or_none(r)
        if cfg is None:
            raise HTTPException(409, "not set up yet: finish onboarding first")
        return cfg

    # ------------------------------------------------------------------ status & onboarding
    @app.get("/api/health")
    def health(r: Path = Depends(get_root)):
        cfg = _cfg_or_none(r)
        return {"version": __version__, "set_up": cfg is not None, "ai": ai_available(),
                "has_cv": onboarding.master_path(r).exists(), "run": _RUN,
                "dry_run": cfg["safety"]["dry_run"] if cfg else True}

    @app.get("/api/sources")
    def sources(r: Path = Depends(get_root), store: Store = Depends(get_store)):
        cfg = _cfg_or_none(r)
        enabled = cfg["sources"]["enabled"] if cfg else onboarding.FREE_DEFAULT
        last = {x["source"]: x for x in store.source_status()}
        out = []
        for name in pbase.known():
            info = pbase.info(name)
            row = {**info, "enabled": name in enabled, "last": last.get(name), "quota": None,
                   "key_set": all(os.environ.get(k) for k in info["needs"])}
            if cfg and name in enabled and name == "apify" and row["key_set"]:
                try:
                    row["quota"] = loader.create_from_config(name, r, cfg).quota()
                except Exception:  # noqa: BLE001
                    pass
            out.append(row)
        return out

    @app.post("/api/cv")
    async def upload_cv(file: UploadFile = File(...), r: Path = Depends(get_root)):
        from .cv.reader import MAX_BYTES, CVReadError  # noqa: PLC0415

        data = await file.read(MAX_BYTES + 1)
        try:
            suggestion = onboarding.import_cv(r, data, file.filename or "cv.txt")
        except CVReadError as ex:
            raise HTTPException(422, str(ex)) from None
        master = onboarding.load_master(r) or {}
        return {"suggestion": suggestion, "cv": _public_cv(master)}

    @app.get("/api/cv")
    def get_cv(r: Path = Depends(get_root)):
        m = onboarding.load_master(r)
        if not m:
            raise HTTPException(404, "no CV imported yet")
        from .cv import builder  # noqa: PLC0415

        return {"cv": _public_cv(m), "suggestion": builder.suggest(m)}


    @app.post("/api/onboarding")
    def onboard(body: Onboard, r: Path = Depends(get_root)):
        if onboarding.has_any_setup(r) and not body.force:
            raise HTTPException(409, "already set up (send force=true to overwrite config.json and profile.md)")
        from .cv import builder  # noqa: PLC0415

        if body.llm_provider == "claude-cli" and not ai_available()["claude-cli"]:
            raise HTTPException(422, "Claude Code is not installed here (inside Docker it never is): "
                                     "choose 'none', or 'anthropic' with ANTHROPIC_API_KEY in .env")
        master = onboarding.load_master(r)
        suggestion = builder.suggest(master) if master else None
        home = body.home.strip()
        if suggestion and home:
            suggestion["profile"]["location"] = home
        overrides: dict[str, Any] = {"llm.provider": body.llm_provider}
        if body.titles:
            overrides["search.titles"] = body.titles
        places = list(dict.fromkeys(([home] if home else []) + [x.strip() for x in body.locations if x.strip()]))
        if places:
            overrides["search.locations"] = [{"name": x} for x in places]
        if body.work_modes:
            overrides["search.work_modes"] = body.work_modes
        unknown = [s for s in body.sources if s not in pbase.known()]
        if unknown:
            raise HTTPException(422, f"unknown source(s): {', '.join(unknown)}")
        try:
            cfg = onboarding.build_config(suggestion, body.sources or list(onboarding.FREE_DEFAULT), overrides)
        except cfgmod.ConfigError as ex:
            raise HTTPException(422, str(ex)) from None
        text = builder.profile_md(suggestion) if suggestion else onboarding.example_profile()
        written = onboarding.write_setup(r, cfg, text)
        return {"written": written, "config": cfg}

    # ------------------------------------------------------------------ settings & profile
    @app.get("/api/settings")
    def get_settings(r: Path = Depends(get_root)):
        cfg = need_cfg(r)
        prof_text = (r / "profile.md").read_text(encoding="utf-8") if (r / "profile.md").exists() else ""
        return {"config": cfg, "profile_md": prof_text, "editable": sorted(EDITABLE), "statuses": list(STATUSES)}


    @app.put("/api/settings")
    def put_settings(body: SettingsPatch, r: Path = Depends(get_root)):
        need_cfg(r)
        if body.config:
            bad = [k for k in body.config if k not in EDITABLE]
            if bad:
                raise HTTPException(403, f"not editable here: {', '.join(bad)} (safety settings change only in "
                                         "config.json, by you)")
            raw = json.loads((r / "config.json").read_text(encoding="utf-8"))
            for k, v in body.config.items():
                raw[k] = v
            try:
                cfgmod.merge(copy.deepcopy(cfgmod.DEFAULTS), copy.deepcopy(raw))
                problems = cfgmod.validate(cfgmod.merge(copy.deepcopy(cfgmod.DEFAULTS), copy.deepcopy(raw)))
            except cfgmod.ConfigError as ex:
                raise HTTPException(422, str(ex)) from None
            if problems:
                raise HTTPException(422, "; ".join(problems))
            (r / "config.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if body.profile_md is not None:
            try:
                profmod.parse(body.profile_md)
            except profmod.ProfileError as ex:
                raise HTTPException(422, str(ex)) from None
            (r / "profile.md").write_text(body.profile_md, encoding="utf-8")
        return get_settings(r)

    # ------------------------------------------------------------------ jobs
    @app.get("/api/jobs")
    def jobs(q: str = "", source: str = "", min_score: int = 0, location: str = "", remote: bool = False,
             days: int = 0, tier: str = "", live: str = "", limit: int = Query(50, ge=1, le=500),
             offset: int = Query(0, ge=0),
             store: Store = Depends(get_store)):
        rows = store.jobs(min_score=min_score)
        if tier:
            rows = [j for j in rows if j["tier"] == tier]
        if source:
            wanted = set(source.split(","))
            rows = [j for j in rows if j["source"] in wanted]
        if location:
            rows = [j for j in rows if location.lower() in (j["location"] or "").lower()]
        if remote:
            rows = [j for j in rows if (j.get("work_mode") or "") == "remote"]
        if live:
            rows = [j for j in rows if (j.get("live") or "unknown") == live]
        if days:
            cut = (dt.date.today() - dt.timedelta(days=days)).isoformat()
            rows = [j for j in rows if (j.get("posted_at") or j["first_seen"][:10]) >= cut]
        if q:
            ql = q.lower()
            rows = [j for j in rows if ql in f"{j['title']} {j['company']} {j['description'] or ''}".lower()]
        apps = {a.get("job_id"): a["status"] for a in store.applications() if a.get("job_id")}
        facets = sorted({j["source"] for j in store.jobs()})
        return {"total": len(rows), "sources": facets,
                "items": [_job_light(j, apps.get(j["id"])) for j in rows[offset: offset + limit]]}

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str, store: Store = Depends(get_store)):
        j = store.get_job(job_id)
        if not j:
            raise HTTPException(404, "job not found")
        data = json.loads(j.get("data") or "{}")
        app_row = next((a for a in store.applications() if a.get("job_id") == job_id), None)
        return {**_job_light(j, app_row["status"] if app_row else None), "description": j["description"],
                "breakdown": data.get("breakdown", {}), "skills_have": data.get("skills_have", []),
                "skills_missing": data.get("skills_missing", []), "warnings": data.get("warnings", []),
                "also_on": data.get("also_on", []), "judge": store.judge(job_id), "application": app_row,
                "cv_versions": store.cv_versions(job_id)}


    @app.post("/api/jobs")
    def add_job(body: AddJob, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import addjob  # noqa: PLC0415
        from .scoring import score_job  # noqa: PLC0415

        cfg = need_cfg(r)
        try:
            j = addjob.from_text(body.text, body.title, body.company, body.location, body.url) if body.text \
                else addjob.from_url(body.url)
        except Exception as ex:  # noqa: BLE001 - network or parse problems become a readable 422
            raise HTTPException(422, f"could not add the job: {str(ex)[:160]}") from None
        from .normalize import fingerprint  # noqa: PLC0415

        score_job(j, cfg, profmod.load(r / "profile.md"))
        store.upsert_job({**j.to_row(), "fingerprint": fingerprint(j) if j.company else ""})
        if body.save:
            store.save_job(j.id)
        return {"id": j.id, "score": j.score, "title": j.title}

    @app.post("/api/jobs/{job_id}/hide")
    def hide(job_id: str, store: Store = Depends(get_store)):
        store.set_hidden(job_id, True)
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/verify")
    def verify(job_id: str, store: Store = Depends(get_store)):
        from . import liveness  # noqa: PLC0415

        j = store.get_job(job_id)
        if not j:
            raise HTTPException(404, "job not found")
        state, why = liveness.check(j["url"])
        store.set_live(job_id, state)
        return {"state": state, "reason": why, "warnings": liveness.signals(j)}

    @app.get("/api/jobs/{job_id}/match")
    def match_preview(job_id: str, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from .cv.builder import GENERIC  # noqa: PLC0415
        from .tailor import match, requirements  # noqa: PLC0415

        master = onboarding.load_master(r)
        j = store.get_job(job_id)
        if not j:
            raise HTTPException(404, "job not found")
        if not master:
            raise HTTPException(409, "import your CV first")
        terms = [x for x in master.get("skills", []) if x.lower() not in GENERIC]
        req = requirements.extract(j["description"] or "", j["title"], terms)
        return {"requirements": req, "match": match.analyse(master, req)}


    @app.post("/api/jobs/{job_id}/tailor")
    def tailor(job_id: str, body: TailorBody | None = None, r: Path = Depends(get_root),
               store: Store = Depends(get_store)):
        from . import llm as llmmod  # noqa: PLC0415
        from .tailor import FactualityError, TailorError, tailor_job  # noqa: PLC0415

        cfg = need_cfg(r)
        body = body or TailorBody()
        llm = llmmod.LLM(cfg["llm"]["provider"], cfg["llm"]["model"], cfg["llm"]["max_calls_per_run"])
        try:
            return tailor_job(r, cfg, store, job_id, llm=llm, rephrase=body.rephrase, cover_letter=body.cover_letter)
        except FactualityError as ex:
            return JSONResponse({"detail": str(ex), "problems": ex.problems}, status_code=422)
        except TailorError as ex:
            raise HTTPException(409, str(ex)) from None

    # ------------------------------------------------------------------ CV versions & files
    @app.get("/api/cv-versions")
    def versions(store: Store = Depends(get_store), r: Path = Depends(get_root)):
        out = []
        for v in store.cv_versions():
            folder = r / v["folder"]
            files = sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []
            out.append({**v, "files": files})
        return out

    @app.post("/api/cv-versions/{job_id}/{version}/sent")
    def mark_sent(job_id: str, version: int, sent: bool = True, store: Store = Depends(get_store)):
        store.mark_cv_sent(job_id, version, sent)
        return {"ok": True}

    @app.get("/api/files")
    def files(path: str, r: Path = Depends(get_root)):
        cfg = need_cfg(r)
        out_dir = resolve(r, cfg["paths"]["output_dir"])
        try:
            p = (r / path).resolve()
        except (OSError, ValueError):
            raise HTTPException(400, "bad path") from None
        if out_dir not in p.parents or not p.is_file():
            raise HTTPException(404, "file not found")
        return FileResponse(p, filename=p.name)

    # ------------------------------------------------------------------ applications (kanban)
    @app.get("/api/applications")
    def applications(store: Store = Depends(get_store)):
        return {"statuses": list(STATUSES), "items": store.applications()}


    @app.post("/api/applications")
    def add_application(body: SaveApp, store: Store = Depends(get_store)):
        if body.status not in STATUSES:
            raise HTTPException(422, "unknown status")
        if body.job_id:
            try:
                key = store.save_job(body.job_id)
            except KeyError:
                raise HTTPException(404, "job not found") from None
        elif body.company and body.title:
            store.upsert_application(body.company, body.title, "saved", "manual")
            key = store.app_key(body.company, body.title)
        else:
            raise HTTPException(422, "send job_id, or company and title")
        if body.status != "saved":
            store.move_application(key, body.status)
        return store.get_application(key)


    @app.patch("/api/applications/{key:path}")
    def move(key: str, body: MoveApp, store: Store = Depends(get_store)):
        try:
            row = store.move_application(key, body.status, body.notes)
            if body.status == "interview" and row.get("job_id") and store.get_job(row["job_id"]):
                from . import followup  # noqa: PLC0415

                cfg = _cfg_or_none(app.state.root or project_root())
                if cfg:
                    followup.prep_pack(app.state.root or project_root(), cfg, store, row["job_id"])
            return row
        except KeyError:
            raise HTTPException(404, "application not found") from None
        except ValueError as ex:
            raise HTTPException(422, str(ex)) from None

    @app.delete("/api/applications/{key:path}")
    def delete_app(key: str, store: Store = Depends(get_store)):
        if not store.delete_application(key):
            raise HTTPException(404, "application not found")
        return {"ok": True}

    # ------------------------------------------------------------------ hiring posts, follow-ups, prep, people
    @app.get("/api/posts")
    def list_posts(r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import posts as postsmod  # noqa: PLC0415

        cfg = need_cfg(r)
        rows = store.posts()
        for p in rows:
            if p.get("draft_folder") and (r / p["draft_folder"] / "email.txt").exists():
                p["email"] = (r / p["draft_folder"] / "email.txt").read_text(encoding="utf-8")
                p["email_meta"] = json.loads((r / p["draft_folder"] / "email.json").read_text(encoding="utf-8"))
        s = cfg["safety"]
        return {"items": rows, "audit": postsmod.audit(rows, cfg, store.sent_mail()), "sent": store.sent_mail()[:100],
                "can_send": bool(s["send_emails"] and not s["dry_run"]), "sent_today": store.sent_today(),
                "max_per_day": cfg["posts"]["max_sends_per_day"]}

    @app.post("/api/posts")
    def add_post(body: AddPost, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import postmail  # noqa: PLC0415
        from . import posts as postsmod  # noqa: PLC0415

        cfg = need_cfg(r)
        if len(body.text.strip()) < 20:
            raise HTTPException(422, "paste the whole post text")
        p = postmail.score_post(postsmod.make("manual", body.text, author=body.author, url=body.url), cfg,
                                profmod.load(r / "profile.md"))
        store.upsert_post(p)
        return {"id": p["id"], "score": p["score"], "skip_reason": postsmod.skip_reason(p, cfg, store.sent_mail())}

    @app.post("/api/posts/{post_id}/draft")
    def draft_post(post_id: str, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import llm as llmmod  # noqa: PLC0415
        from . import postmail  # noqa: PLC0415
        from .tailor import FactualityError, TailorError  # noqa: PLC0415

        cfg = need_cfg(r)
        p = store.get_post(post_id)
        if p is None:
            raise HTTPException(404, "post not found")
        if not p["emails"]:
            raise HTTPException(422, "this post has no email address")
        llm = llmmod.LLM(cfg["llm"]["provider"], cfg["llm"]["model"], cfg["llm"]["max_calls_per_run"])
        try:
            return postmail.draft(r, cfg, store, p, llm)
        except FactualityError as ex:
            return JSONResponse({"detail": str(ex), "problems": ex.problems}, status_code=422)
        except TailorError as ex:
            raise HTTPException(409, str(ex)) from None

    @app.put("/api/posts/{post_id}/email")
    def edit_email(post_id: str, body: EmailEdit, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        p = store.get_post(post_id)
        if p is None or not p.get("draft_folder"):
            raise HTTPException(404, "no draft for this post")
        if not 10 <= len(body.text) <= 6000:
            raise HTTPException(422, "the email must be between 10 and 6000 characters")
        (r / p["draft_folder"] / "email.txt").write_text(body.text, encoding="utf-8")
        return {"ok": True}

    @app.post("/api/posts/{post_id}/send")
    def send_post(post_id: str, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import postmail  # noqa: PLC0415

        cfg = need_cfg(r)
        cfgmod.load_dotenv(r / ".env")
        try:
            return postmail.send(r, cfg, store, post_id)
        except postmail.SendRefused as ex:
            raise HTTPException(409, str(ex)) from None
        except Exception as ex:  # noqa: BLE001 - SMTP problems become one readable line
            raise HTTPException(502, f"the mail server refused: {str(ex)[:160]}") from None

    @app.post("/api/posts/{post_id}/skip")
    def skip_post(post_id: str, store: Store = Depends(get_store)):
        store.set_post(post_id, status="skipped", reason="skipped by you")
        return {"ok": True}

    @app.get("/api/followups")
    def get_followups(r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import followup  # noqa: PLC0415

        cfg = need_cfg(r)
        return followup.follow_ups(store, cfg, profmod.load(r / "profile.md").name)

    @app.post("/api/jobs/{job_id}/prep")
    def prep(job_id: str, r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import followup  # noqa: PLC0415

        cfg = need_cfg(r)
        try:
            path = followup.prep_pack(r, cfg, store, job_id)
        except KeyError:
            raise HTTPException(404, "job not found") from None
        return {"path": str(path.relative_to(r)), "text": path.read_text(encoding="utf-8")}

    @app.get("/api/people")
    def get_people(r: Path = Depends(get_root), store: Store = Depends(get_store)):
        from . import followup  # noqa: PLC0415

        prof = profmod.load(r / "profile.md")
        followup.sync_people(store)
        return followup.people(store, prof.get("headline"), prof.name)

    @app.post("/api/people/{key:path}/contacted")
    def contacted(key: str, body: Contacted, store: Store = Depends(get_store)):
        store.set_contacted(key, body.contacted)
        return {"ok": True}

    # ------------------------------------------------------------------ runs & stats
    @app.get("/api/runs")
    def runs(store: Store = Depends(get_store)):
        return {"current": _RUN, "runs": store.runs(30), "sources": store.source_status()}

    @app.post("/api/runs")
    def start_run(r: Path = Depends(get_root)):
        need_cfg(r)
        with _RUN_LOCK:
            if _RUN["state"] == "running":
                raise HTTPException(409, "a run is already in progress")
            _RUN.update(state="running", started=_now(), finished=None, summary=None, error=None)
        threading.Thread(target=_run_pipeline, args=(r,), daemon=True).start()
        return _RUN

    @app.get("/api/stats")
    def get_stats(store: Store = Depends(get_store)):
        return stats.compute(store)

    # ------------------------------------------------------------------ the dashboard itself
    if (WEB_DIST / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "unknown API path (see /api/docs)")
            f = (WEB_DIST / path).resolve()
            if path and WEB_DIST.resolve() in f.parents and f.is_file():
                return FileResponse(f)
            return FileResponse(WEB_DIST / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        def no_ui():
            return JSONResponse({"detail": "the dashboard is not built: cd web && npm ci && npm run build "
                                           "(the Docker image includes it). The API is at /api/docs."})
    return app


def _now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ai_available() -> dict[str, bool]:
    """Which AI writing choices work on this machine (Docker has no Claude Code inside)."""
    return {"none": True, "claude-cli": shutil.which("claude") is not None,
            "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY"))}


def _cfg_or_none(r: Path) -> dict | None:
    try:
        return cfgmod.load(r / "config.json")
    except cfgmod.ConfigError:
        return None


def _public_cv(m: dict) -> dict:
    return {k: v for k, v in m.items() if k != "raw_text"}


def _job_light(j: dict, app_status: str | None) -> dict:
    data = json.loads(j.get("data") or "{}")
    return {"id": j["id"], "source": j["source"], "title": j["title"], "company": j["company"],
            "location": j["location"], "url": j["url"], "score": j["score"], "tier": j["tier"], "why": j["why"],
            "work_mode": j.get("work_mode") or data.get("work_mode", ""), "posted_at": j.get("posted_at") or "",
            "first_seen": j["first_seen"], "salary": j.get("salary") or "", "easy_apply": bool(j["easy_apply"]),
            "live": j.get("live") or "unknown", "warnings": len(data.get("warnings", [])),
            "also_on": [a["source"] for a in data.get("also_on", [])], "application": app_status}


def _run_pipeline(r: Path) -> None:
    from . import pipeline  # noqa: PLC0415

    try:
        cfgmod.load_dotenv(r / ".env")
        cfg = cfgmod.load(r / "config.json")
        prof = profmod.load(r / "profile.md")
        store = Store(resolve(r, cfg["paths"]["data_dir"]) / "forsa.sqlite")
        problems = loader.load_plugins(r, only=cfg["sources"]["enabled"])
        providers = [loader.create_from_config(n, r, cfg) for n in cfg["sources"]["enabled"]]
        try:
            res = pipeline.run(r, cfg, prof, store, providers)
        finally:
            for p in providers:
                if hasattr(p, "close"):
                    p.close()
            store.close()
        _RUN.update(state="done", summary={"new_jobs": res.new_jobs, "scored": res.scored, "steps": problems + res.steps})
    except Exception as ex:  # noqa: BLE001 - shown in the dashboard instead of a stack trace
        log.exception("run failed")
        _RUN.update(state="failed", error=str(ex)[:300])
    finally:
        _RUN["finished"] = _now()


def serve(root: Path, host: str | None = None, port: int | None = None) -> None:
    import uvicorn  # noqa: PLC0415

    host = host or os.environ.get("FORSA_HOST", "127.0.0.1")
    port = int(port or os.environ.get("FORSA_PORT", "8000"))
    cfgmod.load_dotenv(root / ".env")
    uvicorn.run(create_app(root), host=host, port=port, log_level="warning")
