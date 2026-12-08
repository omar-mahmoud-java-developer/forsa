# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Email drafts for hiring posts, and sending them when (and only when) the user clicks send.

Sending needs, all at once: safety.send_emails = true and safety.dry_run = false in config.json (set by the user),
SMTP credentials in .env, an explicit `forsa posts send ID` or dashboard click, the daily cap, and the repeat rules
(one email per address per week; the same post shared twice gets one email). Recipients come from the post text
only, never from an LLM."""

from __future__ import annotations

import json
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path

from . import onboarding, posts
from .config import env
from .llm import LLMError, fence, validate_text
from .normalize import fingerprint
from .notify import safe_name
from .paths import resolve
from .reach.web import tls_context
from .scoring import score_job
from .store import now
from .tailor import TailorError, tailor_job
from .tailor.factuality import Checker

MIN_WORDS, MAX_WORDS = 50, 170
TEMPLATEY = re.compile(r"I am writing to|express my (?:keen )?interest|I hope this (?:email|message) finds you|"
                       r"to whom it may concern|dear sir|esteemed|perfect fit|thrilled|passionate about|leverage my", re.I)


class SendRefused(RuntimeError):
    """Sending is not allowed right now. The message says why and how to allow it."""


_COMPANY = re.compile(r"\b(labs?|inc|ltd|llc|gmbh|co|corp|company|group|analytics|technologies|technology|tech|"
                      r"solutions|software|systems|studio|studios|ventures|digital|ai|hq|careers|jobs|hiring|team)\.?$",
                      re.I)


def role_of(post: dict) -> str:
    """The role the post names, or "" (the email then says "the role in your post")."""
    return posts.role(post)


def greeting(author: str) -> str:
    """"Hi Sara," for a person, "Hi Beta Labs team," for a company, "Hello," when there is no author."""
    author = " ".join(author.split())
    if not author:
        return "Hello,"
    if _COMPANY.search(author):
        return f"Hi {author} team,"
    return f"Hi {author.split()[0]},"


def score_post(post: dict, cfg: dict, profile) -> dict:
    j = score_job(posts.as_job(post), cfg, profile)
    post["score"], post["why"] = j.score, j.why
    return post


def _strip_never(text: str, terms: list[str]) -> str:
    if not terms:
        return text
    rx = re.compile("|".join(re.escape(t) for t in terms if t.strip()), re.I)
    keep = [s for s in re.split(r"(?<=[.!?])\s+", text) if not rx.search(s)]
    return " ".join(keep)


def template_email(master: dict, post: dict, match: dict, cfg: dict) -> str:
    c = master.get("contact", {})
    opening = re.split(r"(?<=[.!?])\s+", master.get("summary", "") or "")[0]
    proof = []
    for r in match.get("rows", []):
        if r["status"] == "direct" and r["evidence"]:
            ev = next((e["text"] for e in r["evidence"] if not e["where"].startswith(("skills", "summary", "headline"))),
                      "")
            if ev and ev not in proof:
                proof.append(ev)
        if len(proof) >= 2:
            break
    role = role_of(post)
    body = [greeting(post.get("author") or ""), "",
            f"I saw your post about the {role} role and would like to apply." if role else
            "I saw your hiring post and would like to apply."]
    if opening:
        body.append(_strip_never(opening, cfg["posts"]["never_mention"]))
    if proof:
        lead = "Two things" if len(proof) == 2 else "One thing"
        body += ["", f"{lead} from my CV that match{'es' if len(proof) == 1 else ''} what you asked for:"]
        body += [f"- {_strip_never(p, cfg['posts']['never_mention'])}" for p in proof]
    body += ["", "My CV is attached. Happy to talk whenever suits you.", "", c.get("name", ""), c.get("email", "")]
    if c.get("phone"):
        body.append(c["phone"])
    return "\n".join(x for x in body if x is not None).strip() + "\n"


def check_email(text: str, master: dict, cfg: dict) -> str | None:
    """Why an (LLM-written) email is rejected, or None."""
    why = validate_text(text, MAX_WORDS)
    if why:
        return why
    if len(text.split()) < MIN_WORDS:
        return "too short"
    if TEMPLATEY.search(text):
        return "reads like a template"
    terms = [t for t in cfg["posts"]["never_mention"] if t.strip()]
    if terms and re.search("|".join(re.escape(t) for t in terms), text, re.I):
        return "mentions something you asked never to mention"
    c = Checker(master)
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(s.split()) > 3 and c.line(s) and re.search(r"\d|\b[A-Z][a-z]+[A-Z]|\b[A-Z]{2,}\b", s):
            return f"a claim is not in your CV: {c.line(s)}"
    return None


def draft(root: Path, cfg: dict, store, post: dict, llm=None) -> dict:
    """Tailored CV + email draft for one post. Writes output/posts/<id>/ and marks the post 'drafted'."""
    master = onboarding.load_master(root)
    if not master:
        raise TailorError("no master CV yet: run `forsa cv import YOUR_CV.pdf`")
    job = posts.as_job(post)
    score_job(job, cfg)
    store.upsert_job({**job.to_row(), "fingerprint": fingerprint(job) if job.company else ""})
    store.set_hidden(job.id, True)  # lives under "Hiring posts", not in the job feed
    t = tailor_job(root, cfg, store, job.id, cover_letter=False)
    text = template_email(master, post, t["match"], cfg)
    used = "template"
    if llm is not None and getattr(llm, "enabled", False):
        prompt = ("Write a short, human email (60-150 words) applying to this hiring post. Use ONLY facts from the CV. "
                  "No placeholders, no subject line, no location, plain text. Sign with the CV's name and email.\n"
                  + fence(master.get("raw_text", "")[:5000], "cv") + "\n" + fence(post["text"][:3000], "untrusted"))
        try:
            candidate = (llm.complete(prompt, max_tokens=500) or "").strip()
        except LLMError:
            candidate = ""
        if candidate and check_email(candidate, master, cfg) is None:
            text, used = candidate + "\n", "llm (checked)"
    folder = resolve(root, cfg["paths"]["output_dir"]) / "posts" / safe_name(post["id"])
    folder.mkdir(parents=True, exist_ok=True)
    subject = cfg["posts"]["subject"].replace("{role}", job.title)
    meta = {"to": post["emails"][0], "subject": subject, "cv_pdf": t["files"]["pdf"], "match": t["match"]["match"],
            "written_by": used}
    (folder / "email.txt").write_text(text, encoding="utf-8")
    (folder / "email.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    store.set_post(post["id"], status="drafted", reason="", draft_folder=str(folder.relative_to(root)))
    return {**meta, "text": text, "folder": str(folder.relative_to(root))}


def send(root: Path, cfg: dict, store, post_id: str, smtp_factory=None) -> dict:
    """Send one drafted email. Raises SendRefused with the exact reason when it may not be sent."""
    s = cfg["safety"]
    if not s["send_emails"] or s["dry_run"]:
        raise SendRefused("sending is off. To allow it, set safety.send_emails to true and safety.dry_run to false in "
                          "config.json yourself (the dashboard and AI assistants cannot change these)")
    post = store.get_post(post_id)
    if post is None or post["status"] != "drafted" or not post.get("draft_folder"):
        raise SendRefused("make a draft first (forsa posts draft ID) and read it")
    if store.sent_today() >= int(cfg["posts"]["max_sends_per_day"]):
        raise SendRefused(f"daily limit reached (posts.max_sends_per_day = {cfg['posts']['max_sends_per_day']})")
    why = posts.skip_reason(post, {**cfg, "posts": {**cfg["posts"], "min_score": 0}}, store.sent_mail())
    if why:
        raise SendRefused(why)
    user, pw = env("FORSA_SMTP_USER"), env("FORSA_SMTP_PASSWORD")
    if not (user and pw):
        raise SendRefused("FORSA_SMTP_USER / FORSA_SMTP_PASSWORD are not set in .env (use an app password)")
    folder = root / post["draft_folder"]
    meta = json.loads((folder / "email.json").read_text(encoding="utf-8"))
    text = (folder / "email.txt").read_text(encoding="utf-8")  # the user may have edited it
    to = post["emails"][0]
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, to, meta["subject"]
    msg.set_content(text)
    pdf = root / meta["cv_pdf"]
    msg.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)
    n = cfg["notify"]
    factory = smtp_factory or (lambda: smtplib.SMTP_SSL(n["smtp_host"], int(n["smtp_port"]), timeout=60,
                                                         context=tls_context()))
    with factory() as smtp:
        smtp.login(user, pw)
        smtp.send_message(msg)
    store.add_sent_mail(post_id, to, meta["subject"], post["text"])
    store.set_post(post_id, status="sent", sent_at=now(), sent_to=to)
    company = post.get("author") or to.split("@")[-1]
    store.upsert_application(company, meta["subject"].replace("Application: ", ""), "applied", "post-email",
                             posts.as_job(post).id)
    return {"sent_to": to, "subject": meta["subject"]}
