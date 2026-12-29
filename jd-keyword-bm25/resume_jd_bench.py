#!/usr/bin/env python3
"""
Lab #5: Resume-to-JD BM25 & Context-Anchored Evidence Density Benchmark
Zero-dependency Python 3 stdlib script.

Reproduces why dumping tech stacks into a flat "Skills" list loses to
context-anchored experience bullets in both modern BM25/NLP screening
and 6-second human first-pass scans.
"""

import math
import re
from collections import Counter

JD_TEXT = """
Senior Backend Engineer (Go / Java, High-Concurrency Payments & Lending)
Requirements:
- 5+ years designing distributed backend services in Java or Go with MySQL and Redis.
- Proven experience tuning MySQL slow queries, index cardinality, and p99 latency under peak traffic.
- Hands-on ownership of Kafka or RocketMQ async pipelines, idempotency, and dead-letter recovery.
- Experience resolving production incidents, memory leaks, or cache stampedes with measurable SLA gains.
- Strong collaboration with product and risk teams to ship reliable ledger and settlement APIs.
"""

CANDIDATES = {
    "A_Flat_Skill_Dump": {
        "skills": "Java, Go, Spring Boot, MySQL, Redis, Kafka, RocketMQ, Docker, Kubernetes, Microservices, Distributed Systems, High Concurrency, Linux, Git.",
        "experience": [
            "Responsible for backend development of core lending system using Java and Spring Boot.",
            "Participated in database design and daily maintenance for payment modules.",
            "Worked with product managers and QA engineers to deliver business features on schedule.",
            "Assisted team members with bug fixes and routine production support.",
        ],
    },
    "B_Duty_Log_No_Metrics": {
        "skills": "Java, MySQL, Redis, Kafka.",
        "experience": [
            "Developed repayment settlement APIs and refactored legacy modules in the credit platform.",
            "Optimized slow SQL queries and adjusted Redis cache expiration policies for order lookups.",
            "Maintained Kafka consumers for repayment notifications and handled retry queues.",
            "Investigated online production alerts and improved overall system stability.",
        ],
    },
    "C_Context_Anchored_Evidence": {
        "skills": "Java 17 / Go 1.22 · MySQL 8 (InnoDB indexing) · Redis Cluster · Kafka · Prometheus/Grafana",
        "experience": [
            "Rewrote 3 composite MySQL indexes and split hot ledger reads onto Redis Cluster with singleflight protection, cutting repayment API p99 latency from 840 ms to 92 ms at 4,200 QPS.",
            "Built an idempotent Kafka settlement pipeline with transactional outbox and dead-letter replay, eliminating 14 monthly duplicate-debit incidents across $18M daily volume.",
            "Diagnosed a Go goroutine leak during peak billing bursts via pprof heap/mutex profiles, dropping RSS memory from 6.4 GB to 1.1 GB and restoring 99.98% SLA.",
            "Partnered with risk and finance leads to ship automated reconciliation APIs, reducing end-of-day settlement drift checks from 3 hours to 4 minutes.",
        ],
    },
    "D_AI_Buzzword_Overfit": {
        "skills": "Java, Go, MySQL, Redis, Kafka, RocketMQ, p99 latency, idempotency, dead-letter recovery, cache stampedes, SLA, ledger, settlement APIs.",
        "experience": [
            "Spearheaded synergistic end-to-end architecture for high-concurrency payments and lending ecosystems with seamless scalability.",
            "Leveraged cutting-edge distributed systems paradigms to orchestrate robust microservice workflows and maximize operational excellence.",
            "Empowered cross-functional stakeholders by championing best-in-class reliability, observability, and transformative backend innovation.",
            "Passionate problem solver committed to delivering world-class mission-critical APIs in fast-paced environments.",
        ],
    },
}

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "onto", "across",
    "using", "under", "with", "your", "their", "over", "via", "per", "all", "are",
    "was", "were", "have", "has", "had", "not", "but", "can", "will", "about", "our",
}

BUZZWORDS = {
    "synergistic", "seamless", "cutting-edge", "orchestrate", "robust", "empowered",
    "championing", "best-in-class", "transformative", "passionate", "world-class",
    "mission-critical", "fast-paced", "responsible", "participated", "assisted",
}

TECH_ANCHORS = {
    "java", "go", "mysql", "redis", "kafka", "rocketmq", "p99", "latency",
    "idempotent", "idempotency", "dead-letter", "sla", "ledger", "settlement",
    "index", "indexes", "singleflight", "pprof", "cache", "qps", "reconciliation",
}

METRIC_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:%|ms|s|gb|mb|qps|m|k|x|hours?|minutes?|monthly|daily)|\$\d+)",
    re.I,
)


def tokenize(text: str):
    return [
        t for t in re.findall(r"[a-z0-9][a-z0-9\-+./]*", text.lower())
        if len(t) >= 2 and t not in STOPWORDS
    ]


def bm25_score(query_tokens, docs_tokens, k1=1.5, b=0.75):
    N = len(docs_tokens)
    avgdl = sum(len(d) for d in docs_tokens) / max(N, 1)
    df = Counter()
    for d in docs_tokens:
        for t in set(d):
            df[t] += 1
    scores = []
    for d in docs_tokens:
        tf = Counter(d)
        dl = len(d)
        s = 0.0
        for q in set(query_tokens):
            if tf[q] == 0:
                continue
            idf = math.log((N - df[q] + 0.5) / (df[q] + 0.5) + 1.0)
            num = tf[q] * (k1 + 1.0)
            den = tf[q] + k1 * (1.0 - b + b * dl / avgdl)
            s += idf * (num / den)
        scores.append(s)
    return scores


def evaluate():
    jd_tokens = tokenize(JD_TEXT)
    names = list(CANDIDATES.keys())
    full_docs = []
    exp_docs = []
    for n in names:
        c = CANDIDATES[n]
        exp_text = " ".join(c["experience"])
        full_docs.append(tokenize(c["skills"] + " " + exp_text))
        exp_docs.append(tokenize(exp_text))

    full_bm25 = bm25_score(jd_tokens, full_docs)
    exp_bm25 = bm25_score(jd_tokens, exp_docs)

    print(
        f"{'Profile':<28} | {'Full BM25':>9} | {'Exp-Only BM25':>13} | "
        f"{'Anchored Bullets':>16} | {'Metrics':>7} | {'Fluff Ratio':>11}"
    )
    print("-" * 102)
    for i, n in enumerate(names):
        bullets = CANDIDATES[n]["experience"]
        anchored = 0
        metrics_cnt = 0
        buzz_cnt = 0
        total_words = 0
        for b in bullets:
            toks = set(tokenize(b))
            has_tech = bool(toks & TECH_ANCHORS)
            m = METRIC_RE.findall(b)
            metrics_cnt += len(m)
            if has_tech and m:
                anchored += 1
            words = re.findall(r"[a-z\-]+", b.lower())
            total_words += len(words)
            buzz_cnt += sum(1 for w in words if w in BUZZWORDS)
        fluff_pct = (buzz_cnt / max(total_words, 1)) * 100.0
        print(
            f"{n:<28} | {full_bm25[i]:9.2f} | {exp_bm25[i]:13.2f} | "
            f"{f'{anchored}/{len(bullets)} ({anchored*100//len(bullets)}%)':>16} | "
            f"{metrics_cnt:7d} | {fluff_pct:10.1f}%"
        )


if __name__ == "__main__":
    evaluate()
