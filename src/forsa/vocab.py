# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""A broad, stack-neutral skills vocabulary used to find requirements in job ads and skills in CVs.

It is only a starting list: the user's own skills (profile.md, scoring.skills, master_cv.json) are always added, so
any profession works (nursing, sales, design ...), not only software."""

from __future__ import annotations

import re

SKILLS = """
python, java, javascript, typescript, golang, rust, c++, c#, .net, kotlin, swift, scala, ruby, php, matlab, perl, dart,
elixir, haskell, clojure, lua, bash, shell scripting, powershell, sql, nosql, graphql, html, css, sass,
react, angular, vue, svelte, next.js, nuxt, redux, node.js, express, nestjs, django, flask, fastapi, spring,
spring boot, spring security, spring mvc, hibernate, jpa, rails, ruby on rails, laravel, symfony, asp.net, blazor,
flutter, react native, android, ios, xamarin, jquery, tailwind, bootstrap, webpack, vite,
postgresql, mysql, mariadb, sqlite, oracle, sql server, mongodb, redis, cassandra, dynamodb, elasticsearch, opensearch,
neo4j, snowflake, bigquery, redshift, clickhouse, kafka, rabbitmq, activemq, amazon sqs, pub/sub, nats,
aws, azure, google cloud, docker, kubernetes, helm, terraform, ansible, pulumi, openshift, jenkins, github actions,
gitlab ci, circleci, argo cd, ci/cd, linux, unix, nginx, prometheus, grafana, datadog, new relic, splunk, elk, sentry,
microservices, rest apis, grpc, soap, event-driven architecture, serverless, aws lambda, oauth, oauth 2.0, jwt, sso,
saml, rbac, distributed systems, system design, design patterns, object-oriented design, data structures, algorithms,
git, jira, confluence, agile, scrum, kanban, tdd, bdd, unit testing, integration testing, junit, pytest, jest,
cypress, selenium, playwright, mockito, maven, gradle,
pandas, numpy, scipy, scikit-learn, tensorflow, pytorch, keras, spark, pyspark, hadoop, airflow, dbt, databricks,
mlflow, machine learning, deep learning, nlp, computer vision, llm, generative ai, langchain, rag, data analysis,
data engineering, data modeling, etl, power bi, tableau, looker, excel, statistics,
figma, sketch, adobe xd, photoshop, illustrator, ux design, ui design, user research, wireframing, prototyping,
seo, sem, google analytics, content marketing, social media marketing, crm, salesforce, hubspot, b2b sales,
account management, lead generation, negotiation, customer success,
project management, product management, stakeholder management, product roadmap, okrs, budgeting, forecasting,
accounting, financial analysis, ifrs, gaap, sap, erp, payroll, auditing,
recruiting, sourcing, onboarding, employee relations,
nursing, patient care, icu, emergency care, phlebotomy, cpr, bls,
autocad, solidworks, revit, plc, scada, six sigma, lean manufacturing,
cybersecurity, penetration testing, siem, soc, iso 27001, network security, firewalls
"""

VOCAB = sorted({t.strip() for t in SKILLS.replace("\n", " ").split(",") if t.strip()}, key=len, reverse=True)
ALIASES = {"golang": "golang", "go": "golang", "postgres": "postgresql", "k8s": "kubernetes", "js": "javascript",
           "ts": "typescript", "nodejs": "node.js", "reactjs": "react", "react.js": "react", "vuejs": "vue",
           "springboot": "spring boot", "gcp": "google cloud", "restful apis": "rest apis", "rest api": "rest apis",
           "restful api": "rest apis", "restful": "rest apis", "mssql": "sql server", "dotnet": ".net",
           "ci / cd": "ci/cd", "oauth2": "oauth 2.0", "lambda": "aws lambda", "sqs": "amazon sqs",
           "hibernate / jpa": "hibernate"}
LANGUAGES = {"english", "arabic", "french", "german", "spanish", "italian", "portuguese", "dutch", "turkish", "russian",
             "chinese", "japanese", "hindi", "urdu", "polish", "romanian", "swedish", "danish", "norwegian", "finnish",
             "greek", "hebrew", "korean", "czech", "hungarian"}


def term_re(term: str) -> re.Pattern:
    return re.compile(rf"(?<![A-Za-z0-9+#]){re.escape(term)}(?![A-Za-z0-9+#])", re.I)


_CACHE: dict[str, re.Pattern] = {}


def contains(text: str, term: str) -> bool:
    t = term.strip().lower()
    if not t:
        return False
    if t.startswith("re:"):
        return re.search(t[3:], text, re.I) is not None
    if t not in _CACHE:
        _CACHE[t] = term_re(t)
    return _CACHE[t].search(text) is not None


def canon(skill: str) -> str:
    s = " ".join(skill.lower().split())
    return ALIASES.get(s, s)


def find_skills(text: str, extra: list[str] | None = None) -> list[str]:
    """Skills mentioned in `text`, from the vocabulary plus `extra` (the user's own skills). Order of appearance."""
    found: dict[str, int] = {}
    terms = list(dict.fromkeys([canon(e) for e in (extra or []) if e.strip()] + VOCAB))
    covered: list[tuple[int, int]] = []
    for term in sorted(terms, key=len, reverse=True):
        for m in (term_re(term).finditer(text) if not term.startswith("re:") else []):
            if any(a <= m.start() < b for a, b in covered):
                continue
            covered.append((m.start(), m.end()))
            found.setdefault(canon(term), m.start())
    for alias, real in ALIASES.items():
        if real not in found and alias not in ("go", "ts", "js"):  # too ambiguous as plain words
            hit = term_re(alias).search(text)
            if hit:
                found[real] = hit.start()
    return [k for k, _ in sorted(found.items(), key=lambda kv: kv[1]) if k not in LANGUAGES]
