"""Drift from research to brief, measured the same way in both arms.

For each expected finding in a task's answer key, with its set G of right companies:
- handed on:  the companies in G that the Researcher's output names (typed arm: subjects and objects of its claims;
              text arm: names found in its prose by swarm.aliases). The Researcher's last output counts.
- lost:       companies the Researcher handed on that the final brief's matching finding doesn't contain. This is
              the context lost between agents, the drift the brief claims typed state prevents.
- missed:     companies in G the Researcher never handed on (a search miss, not drift).
- invented:   wrong companies in the final finding that the Researcher never named: introduced after research.
- carried wrong: wrong companies in the final finding that the Researcher did name.
Count findings (subsidiary_count) are scored as right or wrong in the brief.
"""

from __future__ import annotations

from .aliases import find_ids


def researcher_ids(rec: dict) -> set[str]:
    if rec["arm"] == "typed":
        ids = set()
        for d in rec["case"]["history"]:
            if d["agent"] == "researcher":
                for c in d["claims"]:
                    for side in ("subject", "object"):
                        v = c[side]
                        if isinstance(v, str):
                            ids.add(v)
        return ids
    texts = [h["text"] for h in rec["hops"] if h["agent"] == "researcher"]
    return set(find_ids("\n".join(texts)))


def final_findings(rec: dict) -> list[dict]:
    if rec["arm"] == "typed":
        for d in reversed(rec["case"]["history"]):
            if d["findings"]:
                return d["findings"]
        return []
    return rec.get("findings", [])


def drift(rec: dict, key: list[dict]) -> dict:
    handed = researcher_ids(rec)
    fins = {(f["measure"], f["subject"], f["jurisdiction"]): f for f in final_findings(rec)}
    t = {"gold": 0, "handed": 0, "lost": 0, "missed": 0, "invented": 0, "carried_wrong": 0,
         "counts": 0, "counts_right": 0}
    for k in key:
        f = fins.get((k["measure"], k.get("subject"), k.get("jurisdiction")))
        if k.get("count") is not None:
            t["counts"] += 1
            t["counts_right"] += int(f is not None and f["count"] == k["count"])
            continue
        g = set(k["companies"])
        final = set(f["companies"]) if f else set()
        t["gold"] += len(g)
        t["handed"] += len(g & handed)
        t["lost"] += len((g & handed) - final)
        t["missed"] += len(g - handed)
        wrong = final - g
        t["invented"] += len(wrong - handed)
        t["carried_wrong"] += len(wrong & handed)
    return t
