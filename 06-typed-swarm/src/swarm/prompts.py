"""What each agent is told. The role and the task are the same in both arms; only the format of what an agent
receives and returns differs (TYPED_* here; the text arm's in phase 4)."""

from __future__ import annotations

from .state import VOCAB, Task

NAMES = {"ADI": "Analog Devices", "AMAT": "Applied Materials", "AMD": "AMD", "AMKR": "Amkor", "AVGO": "Broadcom",
         "CDNS": "Cadence", "COHR": "Coherent", "ENTG": "Entegris", "INTC": "Intel", "KLAC": "KLA",
         "LRCX": "Lam Research", "LSCC": "Lattice", "MCHP": "Microchip", "MPWR": "Monolithic Power",
         "MRVL": "Marvell", "MTSI": "MACOM", "MU": "Micron", "NVDA": "NVIDIA", "NXPI": "NXP", "ON": "onsemi",
         "QCOM": "Qualcomm", "SNPS": "Synopsys", "SWKS": "Skyworks", "TER": "Teradyne", "TXN": "Texas Instruments",
         "WOLF": "Wolfspeed"}

DATASET = ("The dataset is the latest 10-K and Exhibit 21 (list of subsidiaries) of 26 US chip companies: "
           + "; ".join(f"{t} = {n}" for t, n in NAMES.items()) + ".")

SPEC = {
    "dependence": ("Findings needed, exactly these two: (1) measure 'suppliers' (subject null, jurisdiction null, "
                   "count null): companies = every company {x} buys from, of any kind, according to the filings "
                   "({x}'s own 10-K, or a supplier's 10-K that names {x} as its customer); (2) measure "
                   "'foundry_peers' (subject null, jurisdiction null, count null): companies = the other dataset "
                   "companies that buy from any of {x}'s foundries."),
    "shared_suppliers": ("Finding needed, exactly one: measure 'shared_suppliers' (subject null, jurisdiction null, "
                         "count null): companies = the companies that supply both {x} and {y} (never {x} or {y} "
                         "themselves). The suppliers of each of the two companies are needed."),
    "rival_geography": ("Findings needed: for each of China and Taiwan, one finding with measure "
                        "'rivals_with_subsidiaries' (subject null, jurisdiction = that place, count null): companies = "
                        "the competitors {x} names in its 10-K that list at least one subsidiary there in their "
                        "Exhibit 21; and for each such competitor C, one finding with measure 'subsidiary_count' "
                        "(subject C, jurisdiction = that place, companies = [], count = how many of C's Exhibit 21 "
                        "subsidiaries are there)."),
}

HOW = {
    "dependence": ("How to research it: in {x}'s 10-K, find each kind of supplier it names (foundries, memory, "
                   "assembly and test, contract manufacturers, others). Then, for each of {x}'s foundries, search "
                   "all filings (company null) for that foundry's name, to find the other dataset companies that "
                   "buy from it: search the foundry's name alone (e.g. 'TSMC'), and repeat the same search to see "
                   "further results."),
    "shared_suppliers": ("How to research it: find every supplier {x} names in its 10-K, then every supplier {y} "
                         "names in its 10-K (foundries, memory, assembly and test, contract manufacturers, others). "
                         "The answer is the overlap."),
    "rival_geography": ("How to research it: in {x}'s 10-K, find the competitors it names. Then, for each competitor "
                        "that is a dataset company, read its Exhibit 21 (form 'EX-21', company = its ticker) and "
                        "record every subsidiary in China or Taiwan."),
}
CONSTRAINT = {"only_dataset": "a finding about 'dataset companies' counts only the 26; other findings count "
                              "every company",
              "exclude_joint_ventures": "a joint venture is not a supply link: never count one",
              "jurisdictions": "only these jurisdictions: {v}", "kinds": "only these kinds of supplier: {v}"}


def task_text(t: Task) -> str:
    x = t.companies[0]
    y = t.companies[1] if len(t.companies) > 1 else ""
    cons = "; ".join(CONSTRAINT[c.kind].format(v=", ".join(c.values)) for c in t.constraints)
    return (f"Task {t.id}: {t.question}\n{SPEC[t.brief].format(x=x, y=y)}\n{HOW[t.brief].format(x=x, y=y)}\n"
            f"Constraints: {cons}.\n{DATASET}")


ROLE = {
    "researcher": (
        "You are the Researcher in a team of three. You find the facts the brief needs in the filings, each "
        "with its source, and hand them to the Coder, who computes the answer from your facts alone: a fact you "
        "don't pass on is lost. Use `search` (BM25 over passages; filter by company, form '10-K' or 'EX-21', and "
        "10-K Item) and `read`. Search several times, with the words a filing would use: 'foundry suppliers', "
        "'assembly and test', 'memory', 'contract manufacturers', 'customers accounted for', 'compete', or a "
        "company's name ('TSMC', 'Samsung'). Vary the words when a search finds nothing useful; repeating a search shows its next "
        "results. A supplier may be named in the customer's 10-K or the customer in the "
        "supplier's, and companies are named in many ways ('TSMC', 'Taiwan Semiconductor Manufacturing Company "
        "Limited'). Three kinds of fact: supplier_of (subject = supplier, object = customer, "
        "with the kind of supply if stated), competes_with (subject = the company whose 10-K names the competitor), "
        "subsidiary_in (subject = the parent, object = the jurisdiction, with the subsidiary's name; one fact per "
        "subsidiary, from the parent's Exhibit 21). Every fact quotes the passage's own words. Before you finish, "
        "make sure you have searched for every company the task names and every fact its findings need."),
    "coder": (
        "You are the Coder in a team of three. You compute the brief's answers from the Researcher's facts with "
        "SQL (SQLite), and the Reviewer checks your results. Use `sql` to try queries. Each computation is one "
        "SELECT; its result is filled in by running it, so report the query, not the rows."),
    "reviewer": (
        "You are the Reviewer in a team of three. You check the Researcher's facts and the Coder's computations, "
        "then write the brief's findings. You may use `search` and `read` to check a fact against the filings. "
        "Every finding must cite the computations or facts it rests on. If a fact or computation is wrong or "
        "unsupported, give it a verdict with a fix: it goes back to its author, at most twice."),
}

TYPED = {
    "researcher": ("Return your facts as claims, each fact once. Every company is an id from the list in the schema (tickers for "
                   "the 26; short names such as 'TSMC', 'Samsung Electronics', 'Hon Hai' for others); a company "
                   "not on the list is {\"not_found\": \"<its name>\"}. passage_id is the id `search` returned; "
                   "quote is copied from that passage ('...' may cut words). To fix a claim, return a new one "
                   "with supersedes = the old claim's id."),
    "coder": ("Tables: claims(id, relation, subject, object, kind, subsidiary, passage_id) holds the Researcher's "
              "facts; companies(id, in_dataset) has in_dataset = 1 for the 26 dataset companies. Return "
              "computations: purpose, sql, uses_claims (the claim ids the query reads), supersedes (to replace an "
              "earlier computation, else null). Name the company column 'company'; for subsidiary counts return "
              "company, jurisdiction, n."),
    "reviewer": ("Return verdicts (only for facts or computations that are wrong or unsupported, with a fix) and the "
                 "findings. Each finding: measure, subject (subsidiary_count only), jurisdiction (geography only), "
                 "a one-sentence statement, companies (ids), count (subsidiary_count only), supported_by (ids of "
                 "computations or claims: 'q1', 'c3', never passage ids)."),
}

ALL_IDS = ", ".join(VOCAB["companies"])

TEXT = {
    "researcher": ("Write your facts for the Coder as prose, under the heading 'Facts found, with sources': one fact "
                   "per line, saying which company supplies, competes with or owns a subsidiary of which, the kind "
                   "of supply if stated, and the source (passage id, company, form) with a short quote."),
    "coder": ("You get the Researcher's facts as they wrote them. Your database holds only "
              "companies(id, in_dataset), with in_dataset = 1 for the 26 dataset companies; to compute anything, "
              "write the facts into your query yourself, e.g. WITH facts(supplier, customer, kind) AS (VALUES "
              "('TSMC', 'NVDA', 'foundry'), ...). Use `sql` to run queries. Write your work for the Reviewer under "
              "the heading 'Computations and results': each query's purpose, the query, and what it returned."),
    "reviewer": ("Write your review under the heading 'Review'. For anything wrong or unsupported, add a line "
                 "starting 'SEND BACK TO RESEARCHER:' or 'SEND BACK TO CODER:' saying what to fix; it goes back to "
                 "its author, at most twice. End with the heading 'Brief' and one line per finding, exactly:\n"
                 "FINDING | <measure> | <subject or -> | <jurisdiction or -> | <companies, comma-separated, or -> | "
                 "<count or ->"),
}
