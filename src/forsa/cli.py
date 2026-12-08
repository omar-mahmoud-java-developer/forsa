# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Single entry point: forsa init | doctor | run | digest | coach | eval | status | answer | login | schedule."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, banner, coach, dashboard, doctor, privacy
from . import config as cfgmod
from . import profile as profmod
from .paths import project_root, resolve
from .providers import base as provbase
from .providers import load_builtins, loader
from .store import Store

EXAMPLES = Path(__file__).parent / "examples"
load_builtins()


def _setup(root: Path):
    cfgmod.load_dotenv(root / ".env")
    cfg = cfgmod.load(root / "config.json")
    prof = profmod.load(root / "profile.md")
    store = Store(resolve(root, cfg["paths"]["data_dir"]) / "forsa.sqlite")
    return cfg, prof, store


def _providers(root: Path, cfg: dict):
    problems = loader.load_plugins(root, only=cfg["sources"]["enabled"])
    for p in problems:
        logging.getLogger("forsa").warning(p)
    return [loader.create_from_config(name, root, cfg) for name in cfg["sources"]["enabled"]]


# ---------------------------------------------------------------- commands

def cmd_init(a, root: Path) -> int:
    """Set up a folder: from your CV when you have one, otherwise with example values. Asks only the essentials."""
    from . import onboarding  # noqa: PLC0415
    from .cv.reader import CVReadError  # noqa: PLC0415

    interactive = not a.yes and sys.stdin.isatty()
    ask = (lambda q, d="": (input(f"{q} [{d}]: ").strip() or d)) if interactive else (lambda q, d="": d)

    def yes(q: str, d: bool = True) -> bool:
        return ask(q + (" (Y/n)" if d else " (y/N)"), "y" if d else "n").lower().startswith("y")
    if onboarding.has_any_setup(root) and not a.force:
        print("config.json / profile.md already exist (use --force to overwrite).")
        return 1
    banner.show(force=True)
    cv_path = a.cv or (ask("Path to your CV (PDF, DOCX or TXT); Enter to skip", "") if interactive else "")
    suggestion = None
    if cv_path:
        try:
            suggestion = onboarding.import_cv(root, Path(cv_path).expanduser().read_bytes(), Path(cv_path).name)
        except (OSError, CVReadError) as ex:
            print(f"Could not use the CV: {ex}\nContinuing with example values; run `forsa cv import FILE` later.")
    if suggestion:
        p, c = suggestion["profile"], suggestion["config"]["search"]
        print(f"\nFrom your CV: {p['name'] or '(no name found)'}, {p['years_experience'] or '?'} years, "
              f"{len(suggestion['skills'])} skills, based in {p['location'] or '(not found)'}")
        for n in suggestion["notes"]:
            print(f"  note: {n}")
        c["titles"] = _list(ask("Job titles to search for", ", ".join(c["titles"])))
        c["locations"] = [{"name": x} for x in _list(ask("Places (city or country, and/or Remote)",
                                                          ", ".join(x["name"] for x in c["locations"])))]
        c["work_modes"] = _list(ask("Work modes (remote, hybrid, onsite)", ", ".join(c["work_modes"])))
        profile_text = onboarding.builder.profile_md(suggestion)
    else:
        profile_text = onboarding.example_profile()
        if interactive:
            print("No CV: using example values (a fake candidate). Edit profile.md and config.json afterwards.")
    sources = ["demo"] if a.offline else list(onboarding.FREE_DEFAULT)
    if interactive and not a.offline:
        print("\nJob sources. Free ones need no account:")
        sources = []
        for name in provbase.known():
            info = provbase.info(name)
            if name in ("demo", "rss", "linkedin"):
                continue
            cost = "free, no key" if info["free"] and not info["needs"] else (
                f"free key: {', '.join(info['needs'])}" if info["free"] else f"paid/credit: {', '.join(info['needs'])}")
            if name in ("greenhouse", "lever", "ashby"):
                cost += "; you list the companies in config.json"
            if yes(f"  {name:10} {info['description']} [{cost}]", name in onboarding.FREE_DEFAULT):
                sources.append(name)
        if yes("  linkedin   LinkedIn public job listing (no sign-in for search; ToS risk, rate limited)", False):
            sources.append("linkedin")
        sources = sources or ["demo"]
    cfg = onboarding.build_config(suggestion, sources)
    if interactive:
        cfg["llm"]["provider"] = ask("AI writing help (none / claude-cli / anthropic)", "none")
    written = onboarding.write_setup(root, cfg, profile_text)
    try:
        from . import agentprompt  # noqa: PLC0415

        agentprompt.write(root, cfgmod.load(root / "config.json"), profmod.load(root / "profile.md"),
                          onboarding.load_master(root))
        written.append("AGENT.md")
    except (cfgmod.ConfigError, profmod.ProfileError):
        pass
    print(f"\nWrote {', '.join(written)}" + (" and master_cv.json" if suggestion else "") +
          ". Safety: dry_run=true, nothing is ever sent or applied unless you change config.json yourself.")
    print(f"Sources: {', '.join(cfg['sources']['enabled'])}")
    if "linkedin" in cfg["sources"]["enabled"] and interactive and yes("Start the LinkedIn sign-in now?", False):
        cmd_login(argparse.Namespace(status=False), root)
    print()
    checks = doctor.run_all(root, probe_linkedin=False)
    print(doctor.format_report(checks))
    print("\nNext: `forsa run` then `forsa serve` (dashboard at http://127.0.0.1:8000).")
    return 0


def _list(text: str) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()]


def cmd_cv(a, root: Path) -> int:
    """forsa cv import FILE [--apply] | forsa cv show"""
    from . import onboarding  # noqa: PLC0415
    from .cv.reader import CVReadError  # noqa: PLC0415

    if a.action == "show":
        cv = onboarding.load_master(root)
        if not cv:
            print("No master CV yet: forsa cv import YOUR_CV.pdf")
            return 1
        print(json.dumps({k: v for k, v in cv.items() if k != "raw_text"}, indent=2, ensure_ascii=False))
        return 0
    if not a.file:
        print("usage: forsa cv import FILE")
        return 2
    try:
        s = onboarding.import_cv(root, Path(a.file).expanduser().read_bytes(), Path(a.file).name)
    except (OSError, CVReadError) as ex:
        print(f"error: {ex}")
        return 2
    print(f"wrote master_cv.json: {s['profile']['name']}, {s['profile']['years_experience'] or '?'} years, "
          f"{len(s['skills'])} skills; titles: {', '.join(s['config']['search']['titles'])}")
    for n in s["notes"]:
        print(f"  note: {n}")
    if a.apply:
        import copy as _copy  # noqa: PLC0415

        cfg = json.loads((root / "config.json").read_text(encoding="utf-8")) if (root / "config.json").exists() \
            else onboarding.example_config()
        before = _copy.deepcopy(cfg)
        onboarding.builder.apply_config(cfg, s["config"])
        (root / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if (root / "profile.md").exists():
            (root / "profile.md.bak").write_text((root / "profile.md").read_text(encoding="utf-8"), encoding="utf-8")
        (root / "profile.md").write_text(onboarding.builder.profile_md(s), encoding="utf-8")
        print("updated config.json (search + scoring.skills) and profile.md (old copy: profile.md.bak)"
              + ("" if before != cfg else "; nothing changed in config.json"))
    else:
        print("config.json and profile.md were NOT changed (add --apply to update them from this CV).")
    return 0


def cmd_tailor(a, root: Path) -> int:
    from . import llm as llmmod  # noqa: PLC0415
    from .tailor import FactualityError, TailorError, tailor_job  # noqa: PLC0415

    cfg, _prof, store = _setup(root)
    llm = llmmod.LLM(cfg["llm"]["provider"], cfg["llm"]["model"], cfg["llm"]["max_calls_per_run"]) if a.rephrase else None
    ids = a.job_ids or [j["id"] for j in store.jobs(tier="best")[: a.top]]
    if not ids:
        print("No job ids given and no 'best' jobs yet. Run `forsa run` first, or `forsa jobs` to list ids.")
        return 1
    rc = 0
    for jid in ids:
        try:
            r = tailor_job(root, cfg, store, jid, llm=llm, rephrase=a.rephrase, cover_letter=not a.no_letter)
        except FactualityError as ex:
            print(f"{jid}: FAILED the factuality check, nothing saved:")
            for p in ex.problems[:10]:
                print(f"  - [{p['where']}] {p['text'][:90]}  -> {p['why']}")
            rc = 3
            continue
        except TailorError as ex:
            print(f"{jid}: {ex}")
            rc = rc or 1
            continue
        m, ats = r["match"], r["ats"]
        print(f"{jid}: v{r['version']} match {m['match']}/100 (required {m['required_covered']}/{m['required_total']})"
              f", factuality pass, ATS {'ok' if ats['ok'] else 'WARN ' + str(ats['checks'])}")
        print(f"  {r['files']['pdf']}\n  {r['files']['docx']}\n  report: {r['files']['report']}")
        if m["gaps"]:
            print(f"  gaps (not added to your CV): {', '.join(m['gaps'][:8])}")
    return rc


def cmd_verify(a, root: Path) -> int:
    """Check that postings are still open (reads each public job page once) and show ghost/scam warnings."""
    from . import liveness  # noqa: PLC0415

    _cfg, _prof, store = _setup(root)
    rows = [store.get_job(i) for i in a.job_ids] if a.job_ids else store.jobs(tier="best")[: a.top]
    for j in rows:
        if j is None:
            continue
        state, why = liveness.check(j["url"])
        store.set_live(j["id"], state)
        warn = liveness.signals(j)
        print(f"{state:7} {j['id']:28} {j['title'][:40]:40} {why}" + (f" | warnings: {'; '.join(warn)}" if warn else ""))
    return 0


def cmd_add(a, root: Path) -> int:
    """Add a job you found yourself: forsa add URL, or forsa add --text FILE --title T --company C."""
    from . import addjob  # noqa: PLC0415
    from .scoring import score_job  # noqa: PLC0415

    cfg, prof, store = _setup(root)
    try:
        if a.text:
            text = sys.stdin.read() if a.text == "-" else Path(a.text).read_text(encoding="utf-8")
            job = addjob.from_text(text, a.title or "", a.company or "", a.location or "", a.url or "")
        elif a.url:
            job = addjob.from_url(a.url)
        else:
            print("usage: forsa add URL   or   forsa add --text FILE --title TITLE [--company C]")
            return 2
    except (OSError, ValueError) as ex:
        print(f"error: {ex}")
        return 2
    from .normalize import fingerprint  # noqa: PLC0415

    score_job(job, cfg, prof)
    store.upsert_job({**job.to_row(), "fingerprint": fingerprint(job) if job.company else ""})
    key = store.save_job(job.id) if a.save else ""
    print(f"added {job.id}: {job.title} | {job.company or '?'} | score {job.score} ({job.tier})"
          + (" | saved to your tracker" if key else ""))
    print(f"next: forsa tailor {job.id}")
    return 0


def cmd_posts(a, root: Path) -> int:
    """Hiring posts: list | audit | add --text FILE | draft ID | send ID | skip ID."""
    from . import llm as llmmod  # noqa: PLC0415
    from . import postmail, posts  # noqa: PLC0415

    cfg, prof, store = _setup(root)
    if a.action == "list":
        rows = store.posts()
        if not rows:
            print("No hiring posts yet. They come from Hacker News (source 'hn'), LinkedIn post searches "
                  "(posts.linkedin_searches) or `forsa posts add --text FILE`.")
        for p in rows:
            print(f"{p['score']:3} {p['status']:8} {p['id']}  {(p['author'] or '?')[:24]:24} {', '.join(p['emails'])[:40]}"
                  + (f"  ({p['reason']})" if p.get("reason") else ""))
        return 0
    if a.action == "audit":
        au = posts.audit(store.posts(), cfg, store.sent_mail())
        print(f"{au['total']} posts, {au['draftable']} can get a draft now")
        for why, n in au["reasons"].items():
            print(f"  {n:4}  {why}")
        print(f"sent so far: {len(store.sent_mail())}")
        return 0
    if a.action == "add":
        if not a.text:
            print("usage: forsa posts add --text FILE [--author NAME] [--url URL]")
            return 2
        text = sys.stdin.read() if a.text == "-" else Path(a.text).read_text(encoding="utf-8")
        p = postmail.score_post(posts.make("manual", text, author=a.author or "", url=a.url or ""), cfg, prof)
        store.upsert_post(p)
        why = posts.skip_reason(p, cfg, store.sent_mail())
        print(f"added {p['id']} (score {p['score']}): " + (f"no draft: {why}" if why else f"next: forsa posts draft {p['id']}"))
        return 0
    if not a.id:
        print(f"usage: forsa posts {a.action} POST_ID")
        return 2
    post = store.get_post(a.id)
    if post is None:
        print(f"unknown post {a.id} (see forsa posts list)")
        return 1
    if a.action == "skip":
        store.set_post(a.id, status="skipped", reason="skipped by you")
        print("skipped")
        return 0
    if a.action == "draft":
        llm = llmmod.LLM(cfg["llm"]["provider"], cfg["llm"]["model"], cfg["llm"]["max_calls_per_run"])
        try:
            d = postmail.draft(root, cfg, store, post, llm)
        except Exception as ex:  # noqa: BLE001
            print(f"error: {ex}")
            return 1
        print(f"draft to {d['to']} ({d['written_by']}), match {d['match']}/100\n  {d['folder']}/email.txt "
              f"(edit it if you like)\n  CV: {d['cv_pdf']}\nsend it yourself, or: forsa posts send {a.id}")
        return 0
    try:
        r = postmail.send(root, cfg, store, a.id)
    except postmail.SendRefused as ex:
        print(f"not sent: {ex}")
        return 3
    print(f"sent to {r['sent_to']}: {r['subject']} (tracked as applied)")
    return 0


def cmd_followups(a, root: Path) -> int:
    from . import followup  # noqa: PLC0415

    cfg, prof, store = _setup(root)
    items = followup.follow_ups(store, cfg, prof.name)
    if not items:
        print(f"Nothing to follow up (applications older than {cfg['tracker']['follow_up_days']} days without news).")
    for f in items:
        print(f"- {f['company']} | {f['title']} (applied {f['created'][:10]})\n{f['draft']}\n")
    return 0


def cmd_prep(a, root: Path) -> int:
    from . import followup  # noqa: PLC0415

    cfg, _prof, store = _setup(root)
    try:
        path = followup.prep_pack(root, cfg, store, a.job_id)
    except KeyError:
        print(f"unknown job {a.job_id} (see forsa jobs)")
        return 1
    print(f"wrote {path.relative_to(root)}")
    return 0


def cmd_agent_prompt(a, root: Path) -> int:
    from . import agentprompt, onboarding  # noqa: PLC0415

    cfg, prof, _store = _setup(root)
    path = agentprompt.write(root, cfg, prof, onboarding.load_master(root))
    print(f"wrote {path.name}: point your AI assistant at it (e.g. 'read AGENT.md first'). It is git-ignored.")
    return 0


def cmd_serve(a, root: Path) -> int:
    """The dashboard + REST API on http://127.0.0.1:8000 (local only by default)."""
    from . import api  # noqa: PLC0415

    banner.show(force=True)
    host = a.host or __import__("os").environ.get("FORSA_HOST", "127.0.0.1")
    port = a.port or int(__import__("os").environ.get("FORSA_PORT", "8000"))
    if not (root / "config.json").exists() and a.init:
        from . import onboarding  # noqa: PLC0415

        onboarding.write_setup(root, onboarding.build_config(None, ["demo"] + onboarding.FREE_DEFAULT),
                               onboarding.example_profile())
        print("No config yet: wrote example files; finish onboarding in the dashboard.")
    print(f"Forsa dashboard: http://{'localhost' if host in ('0.0.0.0', '127.0.0.1') else host}:{port}  (Ctrl+C stops)")
    api.serve(root, host, port)
    return 0


def cmd_stats(a, root: Path) -> int:
    from . import stats  # noqa: PLC0415

    _cfg, _prof, store = _setup(root)
    s = stats.compute(store)
    print(json.dumps(s, indent=2) if a.json else stats.format_text(s))
    return 0


def cmd_jobs(a, root: Path) -> int:
    _cfg, _prof, store = _setup(root)
    rows = store.jobs(min_score=a.min_score)[: a.limit]
    if not rows:
        print("No jobs yet: run `forsa run`.")
    for j in rows:
        print(f"{j['score']:3} {j['tier']:7} {j['id']:28} {j['title'][:44]:44} | {(j['company'] or '')[:24]:24} | "
              f"{(j['location'] or '')[:22]} [{j['source']}]")
        if j.get("why") and not a.short:
            print(f"    why: {j['why'][:200]}")
    if rows and not a.short:
        print("\nFull score breakdown: open the job in the dashboard (`forsa serve`).")
    return 0


def cmd_doctor(a, root: Path) -> int:
    cfgmod.load_dotenv(root / ".env")
    checks = doctor.run_all(root, probe_linkedin=not a.no_probe)
    print(doctor.format_report(checks))
    return doctor.exit_code(checks)


def cmd_run(a, root: Path) -> int:
    from . import pipeline  # noqa: PLC0415

    cfg, prof, store = _setup(root)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s",
                        handlers=[logging.StreamHandler(), _file_handler(root, cfg)])
    providers = _providers(root, cfg)
    driver_factory, closer = _apply_driver(root, cfg)
    try:
        res = pipeline.run(root, cfg, prof, store, providers, dry_run=True if a.dry_run else None,
                           driver_factory=driver_factory)
    finally:
        closer()
        for p in providers:
            if hasattr(p, "close"):
                p.close()
    print(f"\n{'DRY RUN' if res.dry_run else 'LIVE RUN'}: {res.new_jobs} new jobs, {res.scored} scored, "
          f"{res.drafts} drafts, {len(res.applications)} application(s), {len(res.connects)} connect(s)")
    for s in res.steps:
        print(f"  - {s}")
    print(f"  digest: {res.digest_path} ({res.digest_status})")
    print(f"  backends used: {', '.join(sorted(set(res.backends))) or 'none'}")
    return 0


def _apply_driver(root: Path, cfg: dict):
    """A browser driver only when auto_apply is on, LinkedIn is a source and the [apply] extra is installed."""
    if not (cfg["safety"]["auto_apply"] and "linkedin" in cfg["sources"]["enabled"]):
        return None, lambda: None
    try:
        from .apply.browser import PatchrightDriver  # noqa: PLC0415

        drv = PatchrightDriver(resolve(root, cfg["paths"]["sessions_dir"]), headless=True)
    except Exception as ex:  # noqa: BLE001
        logging.getLogger("forsa").warning("no browser driver (%s); applications are skipped", ex)
        return None, lambda: None
    return (lambda: drv), drv.close


def _file_handler(root: Path, cfg: dict) -> logging.Handler:
    d = root / "logs"
    d.mkdir(exist_ok=True)
    return logging.FileHandler(d / "forsa.log", encoding="utf-8")


def cmd_digest(a, root: Path) -> int:
    from . import notify  # noqa: PLC0415

    cfg, prof, store = _setup(root)
    html_text = notify.build_digest(root, store, prof, cfg, cfg["safety"]["dry_run"], [], [])
    print(f"wrote {notify.write_digest(root, cfg, html_text)}")
    if a.send:
        print(notify.send_digest(cfg, html_text, cfg["safety"]["dry_run"]))
    return 0


def cmd_coach(a, root: Path) -> int:
    cfg, _prof, store = _setup(root)
    path = resolve(root, cfg["paths"]["data_dir"]) / "suggestions.json"
    if a.apply:
        by_id = {s["id"]: s for s in coach.load(path)}
        if a.apply not in by_id:
            print(f"no suggestion '{a.apply}'")
            return 1
        try:
            print(coach.apply_suggestion(root / "config.json", by_id[a.apply]))
        except coach.Refused as ex:
            print(f"refused: {ex}")
            return 1
        return 0
    items = coach.suggest(store, cfg)
    coach.save(path, items)
    if not items:
        print("No suggestions yet.")
    for s in items:
        print(f"- [{s['id']}] {s['why']}")
    print("\nApply one with: forsa coach --apply <id>   (safety settings can never be changed by the Coach)")
    return 0


def cmd_eval(a, root: Path) -> int:
    from . import evals  # noqa: PLC0415

    return evals.main(root, a.cases)


def cmd_status(a, root: Path) -> int:
    cfg, _prof, store = _setup(root)
    last = store.last_run()
    print(f"forsa {__version__}  dry_run={cfg['safety']['dry_run']}  jobs={len(store.jobs())}")
    print(f"last run: {last['at'] if last else 'never'}")
    for f in store.flags():
        print(f"  needs you: {f['title'] or f['job_id']}: {f['reason']}")
    return 0


def cmd_answer(a, root: Path) -> int:
    if any(c in (a.question + a.answer) for c in "\r\n"):
        print("error: question and answer must be a single line")
        return 2
    p = root / "profile.md"
    text = p.read_text(encoding="utf-8")
    line = f"- {a.question.strip().lower()}: {a.answer.strip()}\n"
    if "## Answers" not in text:
        text += "\n## Answers\n"
    head, _, tail = text.partition("## Answers\n")
    p.write_text(head + "## Answers\n" + line + tail, encoding="utf-8")
    print("saved to profile.md; jobs that were waiting for this answer will be retried on the next run.")
    return 0


def cmd_login(a, root: Path) -> int:
    from .reach.mcp_client import McpUnavailable, login_command  # noqa: PLC0415

    cfg = cfgmod.load(root / "config.json")
    sessions = resolve(root, cfg["paths"]["sessions_dir"])
    sessions.mkdir(mode=0o700, parents=True, exist_ok=True)
    if getattr(a, "apply_browser", False):
        from .apply.browser import sign_in_interactively  # noqa: PLC0415

        sign_in_interactively(sessions)
        return 0
    try:
        cmd = login_command(sessions)
    except McpUnavailable as ex:
        print(f"cannot start the LinkedIn server: {ex}")
        return 1
    if a.status:
        cmd = [c for c in cmd if c != "--login"] + ["--status"]
    print("A browser window opens: sign in to LinkedIn YOURSELF. This tool never sees your password.\n")
    return subprocess.call(cmd)


def cmd_providers(a, root: Path) -> int:
    cfgmod.load_dotenv(root / ".env")
    try:
        enabled = cfgmod.load(root / "config.json")["sources"]["enabled"]
    except cfgmod.ConfigError:
        enabled = []
    problems = loader.load_plugins(root, only=enabled)
    for name in provbase.known():
        print(f"{'*' if name in enabled else ' '} {name}")
    files = [f.stem for f in loader.plugin_files(root)]
    if files:
        print("\nplugin files in ./plugins (imported only when listed in sources.enabled): " + ", ".join(files))
    print("\n* = enabled in config.json. Your own sources go in ./plugins/ (forsa new-provider NAME).")
    for p in problems:
        print(f"problem: {p}")
    return 1 if problems else 0


def cmd_new_provider(a, root: Path) -> int:
    try:
        path = loader.scaffold(root, a.name)
    except FileExistsError as ex:
        print(f"already exists: {ex}")
        return 1
    print(f"created {path.relative_to(root)}. Edit it, then add its name to sources.enabled in config.json.")
    return 0


def cmd_privacy_check(a, root: Path) -> int:
    findings = privacy.scan(root, a.term)
    print(privacy.format_report(findings))
    return 1 if findings else 0


def cmd_dashboard(a, root: Path) -> int:
    cfg, prof, store = _setup(root)
    path = dashboard.write(root, cfg, store, prof.name)
    print(f"wrote {path} (a local file: open it in your browser; nothing is served or sent)")
    return 0


def cmd_applications(a, root: Path) -> int:
    _cfg, _prof, store = _setup(root)
    apps = store.applications()
    if not apps:
        print("No applications tracked yet.")
    for x in apps:
        print(f"{x['status']:10} {x['company']} | {x['title']}  ({x['updated'][:10]}, {x['source']})")
    return 0


def cmd_track(a, root: Path) -> int:
    """Add or update an application by hand: forsa track "Company" "Role" --status interview."""
    _cfg, _prof, store = _setup(root)
    store.upsert_application(a.company, a.title, a.status, "manual")
    print(f"tracked: {a.company} | {a.title} -> {a.status}")
    return 0


def cmd_people(a, root: Path) -> int:
    cfg, _prof, store = _setup(root)
    if a.action == "purge":
        days = 0 if a.all else int(cfg["search"]["recruiters"]["keep_days"])
        print(f"deleted {store.purge_people(days)} contact(s)" + (" (all)" if a.all else f" older than {days} days"))
        return 0
    from . import followup  # noqa: PLC0415

    prof = profmod.load(root / "profile.md")
    for p in followup.people(store, prof.get("headline"), prof.name):
        mark = "x" if p.get("contacted") else " "
        print(f"[{mark}] {p['kind']:12} {p['name']}: {p['why']}\n      message: {p['message']}")
    return 0


def cmd_templates(a, root: Path) -> int:
    """Copy the default templates to ./templates so you can edit them (your copies win over the defaults)."""
    src = Path(__file__).parent / "default_templates"
    dst = root / "templates"
    n = 0
    for f in src.rglob("*"):
        if f.is_file():
            target = dst / f.relative_to(src)
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, target)
            n += 1
    print(f"copied {n} template(s) to templates/ (edit them; existing files were kept).")
    return 0


def cmd_reset_session(a, root: Path) -> int:
    cfg = cfgmod.load(root / "config.json")
    d = resolve(root, cfg["paths"]["sessions_dir"])
    if d.exists():
        shutil.rmtree(d)
    print(f"removed {d.relative_to(root)}; run 'forsa login' to sign in again.")
    return 0


def cmd_schedule(a, root: Path) -> int:
    from . import schedule  # noqa: PLC0415

    cfg = cfgmod.load(root / "config.json")
    times = cfg["schedule"]["times"]
    if a.kind == "cron":
        print(schedule.cron(root, times))
    elif a.kind == "systemd":
        for name, text in schedule.systemd(root, times).items():
            print(f"# ~/.config/systemd/user/{name}\n{text}")
    else:
        print(schedule.windows(root, times))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="forsa", description="Safe-by-default job-search agent.")
    class _Version(argparse.Action):
        def __call__(self, parser, namespace, values, option_string=None):
            banner.show(force=True)
            print(f"forsa {__version__}")
            parser.exit()

    ap.add_argument("--version", action=_Version, nargs=0, help="show the version")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="set up this folder (from your CV if you have one), then run doctor")
    s.add_argument("--cv", help="your CV (PDF, DOCX, TXT or MD): builds master_cv.json, profile.md and the search")
    s.add_argument("--yes", action="store_true", help="no questions: accept the proposed (or example) values")
    s.add_argument("--offline", action="store_true", help="only the offline demo source (no network)")
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("cv", help="import your CV into master_cv.json (import FILE [--apply]) or show it")
    s.add_argument("action", choices=["import", "show"])
    s.add_argument("file", nargs="?")
    s.add_argument("--apply", action="store_true", help="also update config.json and profile.md from the CV")
    s = sub.add_parser("tailor", help="tailored CV (DOCX + PDF), match report, diff and drafts for job(s)")
    s.add_argument("job_ids", nargs="*", help="job ids (see `forsa jobs`); none = the top 'best' jobs")
    s.add_argument("--top", type=int, default=3)
    s.add_argument("--rephrase", action="store_true", help="let the configured LLM reword bullets (each is checked)")
    s.add_argument("--no-letter", action="store_true", help="skip the cover letter and outreach drafts")
    s = sub.add_parser("verify", help="check that jobs are still open; flag ghost/scam signals")
    s.add_argument("job_ids", nargs="*")
    s.add_argument("--top", type=int, default=10)
    s = sub.add_parser("add", help="add a job by URL (or --text FILE) and score it")
    s.add_argument("url", nargs="?")
    s.add_argument("--text", help="file with the job ad text ('-' = stdin)")
    s.add_argument("--title")
    s.add_argument("--company")
    s.add_argument("--location")
    s.add_argument("--save", action="store_true", help="also put it on your tracker as 'saved'")
    s = sub.add_parser("serve", help="dashboard + REST API at http://127.0.0.1:8000")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--init", action="store_true", help="first start: create example files if none exist")
    s = sub.add_parser("posts", help="hiring posts that ask for CVs by email: list, audit, add, draft, send, skip")
    s.add_argument("action", choices=["list", "audit", "add", "draft", "send", "skip"], nargs="?", default="list")
    s.add_argument("id", nargs="?")
    s.add_argument("--text", help="with add: file with the post text ('-' = stdin)")
    s.add_argument("--author")
    s.add_argument("--url")
    sub.add_parser("followups", help="applications to follow up on, with a draft note")
    s = sub.add_parser("prep", help="interview prep pack for a job: output/prep/<job>.md")
    s.add_argument("job_id")
    sub.add_parser("agent-prompt", help="write AGENT.md: a brief for AI assistants built from YOUR profile")
    s = sub.add_parser("stats", help="your funnel: replies and interviews by source, score and tailored CV")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("jobs", help="list stored jobs with ids and scores")
    s.add_argument("--min-score", type=int, default=0)
    s.add_argument("--limit", type=int, default=30)
    s.add_argument("--short", action="store_true", help="one line per job, without the reasons")
    s = sub.add_parser("doctor", help="check dependencies, config, profile, session, email")
    s.add_argument("--no-probe", action="store_true", help="do not start the LinkedIn server")
    s = sub.add_parser("run", help="run the pipeline once")
    s.add_argument("--dry-run", action="store_true", help="force dry run (nothing sent, applied or connected)")
    s = sub.add_parser("digest", help="rebuild output/digest.html")
    s.add_argument("--send", action="store_true")
    s = sub.add_parser("coach", help="suggest config changes (never safety settings)")
    s.add_argument("--apply", metavar="ID")
    s = sub.add_parser("eval", help="score synthetic cases and report regressions")
    s.add_argument("--cases", default=None)
    sub.add_parser("status")
    s = sub.add_parser("answer", help="save an answer for application questions into profile.md")
    s.add_argument("question")
    s.add_argument("answer")
    s = sub.add_parser("login", help="sign in to LinkedIn through the MCP server's own login")
    s.add_argument("--status", action="store_true")
    s.add_argument("--apply-browser", action="store_true", help="sign in for the experimental Easy Apply browser")
    sub.add_parser("reset-session", help="delete the local LinkedIn session folder")
    sub.add_parser("dashboard", help="write output/dashboard.html (local file, no server)")
    sub.add_parser("applications", help="list tracked applications")
    s = sub.add_parser("track", help="add/update an application by hand")
    s.add_argument("company")
    s.add_argument("title")
    s.add_argument("--status", default="applied",
                   choices=["saved", "applied", "viewed", "interview", "offer", "rejected", "ghosted"])
    s = sub.add_parser("people", help="list or delete discovered recruiters")
    s.add_argument("action", choices=["list", "purge"], nargs="?", default="list")
    s.add_argument("--all", action="store_true", help="with purge: delete every stored contact")
    sub.add_parser("templates", help="copy the default templates to ./templates so you can edit them")
    sub.add_parser("providers", help="list available sources (built in and from ./plugins)")
    s = sub.add_parser("new-provider", help="create ./plugins/NAME.py to add your own source")
    s.add_argument("name")
    s = sub.add_parser("privacy-check", help="scan this folder for personal data before you publish it")
    s.add_argument("--term", action="append", default=[], help="extra word to look for (name, handle...); repeatable")
    s = sub.add_parser("schedule", help="print cron / systemd / Windows scheduling snippets")
    s.add_argument("kind", choices=["cron", "systemd", "windows"])
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = project_root()
    handler = {"init": cmd_init, "doctor": cmd_doctor, "run": cmd_run, "digest": cmd_digest, "coach": cmd_coach,
               "eval": cmd_eval, "status": cmd_status, "answer": cmd_answer, "login": cmd_login,
               "reset-session": cmd_reset_session, "schedule": cmd_schedule, "providers": cmd_providers,
               "new-provider": cmd_new_provider, "dashboard": cmd_dashboard, "applications": cmd_applications,
               "track": cmd_track, "cv": cmd_cv, "tailor": cmd_tailor, "jobs": cmd_jobs,
               "verify": cmd_verify, "add": cmd_add, "stats": cmd_stats,
               "agent-prompt": cmd_agent_prompt, "serve": cmd_serve, "posts": cmd_posts,
               "followups": cmd_followups, "prep": cmd_prep, "people": cmd_people, "templates": cmd_templates, "privacy-check": cmd_privacy_check}[args.cmd]
    try:
        return handler(args, root)
    except (cfgmod.ConfigError, profmod.ProfileError) as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
