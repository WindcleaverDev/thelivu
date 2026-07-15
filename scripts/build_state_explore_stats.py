#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHUNKS = ROOT / "data" / "chunks" / "chunks.jsonl"
DEFAULT_SOURCE_LINKS = ROOT / "data" / "source_links"
DEFAULT_OUTPUT = ROOT / "web" / "public" / "explore" / "state_stats.json"

STATE_ALIASES = {
    "Andaman and Nicobar Islands": "Andaman & Nicobar Islands",
    "Dadra and Nagar Haveli": "Dadra & Nagar Haveli",
    "Dadra Nagar & Haveli": "Dadra & Nagar Haveli",
    "Daman and Diu": "Daman & Diu",
    "Chhatisgarh": "Chhattisgarh",
    "Jammu and Kashmir": "Jammu & Kashmir",
    "Nct Of Delhi": "Delhi",
    "National Capital Territory Of Delhi": "Delhi",
    "Orissa": "Odisha",
    "Pondicherry": "Puducherry",
    "Uttaranchal": "Uttarakhand",
}

SOURCE_LINK_GLOB = "sansad_links_ls*_v2_cached.jsonl"
TOP_N = 8
MIN_OVER_INDEX_COUNT = 25


def split_people_field(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def normalise_state(value: str) -> str:
    state = " ".join(value.replace("\u00a0", " ").split()).title()
    return STATE_ALIASES.get(state, state)


def load_source_statuses(source_dir: Path) -> dict[str, dict[str, Any]]:
    statuses: dict[str, dict[str, Any]] = {}
    for path in sorted(source_dir.glob(SOURCE_LINK_GLOB)):
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                row_id = str(row.get("id") or "")
                if not row_id:
                    continue
                statuses[row_id] = {
                    "status": row.get("status") or "unknown",
                    "source_url": row.get("source_url") or "",
                }
    return statuses


def top_counter(counter: Counter, n: int = TOP_N) -> list[dict[str, Any]]:
    return [{"name": name, "count": count} for name, count in counter.most_common(n)]


def mp_state_pairs(mp_names: list[str], parties: list[str], states: list[str]) -> list[tuple[str, str, str]]:
    if not mp_names or not states:
        return []
    if len(mp_names) == len(states):
        pairs = []
        for index, mp_name in enumerate(mp_names):
            party = parties[index] if index < len(parties) else ""
            pairs.append((mp_name, party, states[index]))
        return pairs

    if len(states) == 1:
        return [(mp_name, parties[index] if index < len(parties) else "", states[0]) for index, mp_name in enumerate(mp_names)]

    return []


def build_state_stats(chunks_path: Path, source_statuses: dict[str, dict[str, Any]]) -> dict[str, Any]:
    states: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "total_questions": 0,
        "starred_count": 0,
        "unstarred_count": 0,
        "unique_mps": set(),
        "unique_ministries": set(),
        "by_lok_sabha": Counter(),
        "by_year": Counter(),
        "top_ministries": Counter(),
        "top_mps": Counter(),
        "top_parties": Counter(),
        "source_status": Counter(),
    })
    national_ministries: Counter = Counter()
    total_records = 0

    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            row_id = str(row.get("id") or "")
            meta = row.get("metadata") or {}
            raw_states = [normalise_state(state) for state in split_people_field(meta.get("state"))]
            state_names = sorted(set(raw_states))
            if not state_names:
                continue

            total_records += 1
            ministry = (meta.get("ministry") or "UNKNOWN").strip() or "UNKNOWN"
            date = meta.get("date") or ""
            year = date[:4] if len(date) >= 4 else "unknown"
            lok_sabha = str(meta.get("lok_sabha_number") or "unknown")
            question_type = (meta.get("question_type") or "").strip().casefold()
            source_status = source_statuses.get(row_id, {}).get("status") or "unknown"
            mp_names = split_people_field(meta.get("mp_name"))
            parties = split_people_field(meta.get("party"))
            pairs = mp_state_pairs(mp_names, parties, raw_states)

            national_ministries[ministry] += 1

            for state in state_names:
                bucket = states[state]
                bucket["total_questions"] += 1
                if question_type == "starred":
                    bucket["starred_count"] += 1
                elif question_type == "unstarred":
                    bucket["unstarred_count"] += 1

                bucket["unique_ministries"].add(ministry)
                bucket["by_lok_sabha"][lok_sabha] += 1
                bucket["by_year"][year] += 1
                bucket["top_ministries"][ministry] += 1
                bucket["source_status"][source_status] += 1

            if pairs:
                for mp_name, party, state in pairs:
                    bucket = states[normalise_state(state)]
                    bucket["unique_mps"].add(mp_name)
                    bucket["top_mps"][(mp_name, party)] += 1
                    if party:
                        bucket["top_parties"][party] += 1
            else:
                for state in state_names:
                    bucket = states[state]
                    for mp_name in mp_names:
                        bucket["unique_mps"].add(mp_name)
                        bucket["top_mps"][(mp_name, "")] += 1
                    for party in parties:
                        bucket["top_parties"][party] += 1

    national_total = sum(national_ministries.values())
    state_payloads = []
    for state, bucket in sorted(states.items()):
        total = bucket["total_questions"]
        over_indexed = []
        for ministry, count in bucket["top_ministries"].items():
            if count < MIN_OVER_INDEX_COUNT:
                continue
            state_share = count / total if total else 0
            national_share = national_ministries[ministry] / national_total if national_total else 0
            if not national_share:
                continue
            over_indexed.append({
                "ministry": ministry,
                "count": count,
                "share": round(state_share, 5),
                "national_share": round(national_share, 5),
                "lift": round(state_share / national_share, 2),
            })
        over_indexed.sort(key=lambda item: (item["lift"], item["count"]), reverse=True)

        state_payloads.append({
            "state": state,
            "total_questions": total,
            "starred_count": bucket["starred_count"],
            "unstarred_count": bucket["unstarred_count"],
            "unique_mps": len(bucket["unique_mps"]),
            "unique_ministries": len(bucket["unique_ministries"]),
            "by_lok_sabha": dict(sorted(bucket["by_lok_sabha"].items())),
            "by_year": dict(sorted(bucket["by_year"].items())),
            "top_ministries": [
                {"ministry": name, "count": count}
                for name, count in bucket["top_ministries"].most_common(TOP_N)
            ],
            "top_mps": [
                {"mp_name": mp_name, "party": party, "count": count}
                for (mp_name, party), count in bucket["top_mps"].most_common(TOP_N)
            ],
            "top_parties": top_counter(bucket["top_parties"], TOP_N),
            "source_coverage": dict(sorted(bucket["source_status"].items())),
            "over_indexed_ministries": over_indexed[:TOP_N],
        })

    return {
        "version": 1,
        "generated_from": str(chunks_path.relative_to(ROOT)),
        "total_records": total_records,
        "state_count": len(state_payloads),
        "metrics": {
            "total_questions": "Questions involving at least one MP from the state. Multi-state questions count once for each represented state.",
            "over_indexed_ministries": f"Ministries with at least {MIN_OVER_INDEX_COUNT} state records, ranked by state share divided by national share.",
        },
        "states": state_payloads,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Explore state-level aggregate stats.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--source-links", type=Path, default=DEFAULT_SOURCE_LINKS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    source_statuses = load_source_statuses(args.source_links)
    payload = build_state_stats(args.chunks, source_statuses)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.output} with {payload['state_count']} states")


if __name__ == "__main__":
    main()
