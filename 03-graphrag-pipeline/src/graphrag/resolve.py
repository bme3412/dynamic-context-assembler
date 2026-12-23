"""Entity resolution: turn extracted name strings into one entity per real company and person.

Companies
- Each mention gets a strict key (name without punctuation, legal suffix spelled one way: 'Corp' =
  'Corporation', but 'Inc' != 'Corporation') and a loose key (no legal suffix).
- A corpus filer is matched first: by strict key, ticker, a short alias list for brand names that differ from
  the legal name ('onsemi'), and by loose key unless the mention is a subsidiary with a different legal
  suffix: 'Broadcom Corporation' is a subsidiary of Broadcom Inc., not Broadcom Inc.
- Then EDGAR's list of listed companies, the same way. A mention with a parenthesised short form
  ('Taiwan Semiconductor Manufacturing Company (TSMC)') is tried without it, then as the short form.
- A company that matches nothing is keyed by its strict name. Unlisted companies named outside Exhibit 21
  (suppliers, customers, competitors) are merged by loose key afterwards (`unlisted_key`), so 'Samsung
  Electronics Co., Ltd.' and 'Samsung Electronics' are one supplier; subsidiaries keep their strict keys.

People
- Names are folded (accents, case), stripped of honorifics and suffixes, and blocked by surname.
- Within a block, full names merge when their given names are compatible: equal, an initial, or a prefix
  ('J. Robert' ~ 'James Robert', 'Jen-Hsun' ~ 'Jensen' fails, 'Jen' ~ 'Jensen' passes).
- A surname-only mention ('Mr. Wallace') joins a full-name person only when exactly one person with that
  surname appears in the same filer's documents; otherwise it stays its own entity.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from .gold import PARTICLES
from .text import fold

HONORIFICS = {"mr", "mrs", "ms", "miss", "dr", "prof", "sir", "messrs"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "phd", "md", "esq", "cpa"}
ORG_WORDS = re.compile(
    r"\b(inc|incorporated|corp|corporation|company|co|llc|llp|ltd|limited|plc|holdings|group|partners|"
    r"technologies|systems|electric|n\.?v|s\.?a|ag|gmbh|board|committee|fund|trust)\b\.?", re.IGNORECASE)
SUFFIX_FORMS = {"corp": "corporation", "incorporated": "inc", "co": "company", "ltd": "limited",
                "l l c": "llc", "n v": "nv", "b v": "bv", "s a": "sa"}
LEGAL = {"inc", "corporation", "company", "limited", "llc", "plc", "nv", "bv", "sa", "ag", "gmbh", "lp", "llp",
         "sarl", "srl", "pte", "pty", "kk", "spa", "sas", "ab", "oy", "as", "ulc"}
# Brand names that differ from the legal name and that no rule derives. Kept short on purpose.
BRAND_ALIASES = {"onsemi": "ON", "ti": "TXN", "adi": "ADI", "kla tencor": "KLAC", "nxp": "NXPI", "macom": "MTSI",
                 "amd": "AMD", "intel": "INTC", "nvidia": "NVDA", "qualcomm": "QCOM", "broadcom": "AVGO",
                 "microchip": "MCHP", "lattice": "LSCC", "skyworks": "SWKS", "marvell": "MRVL", "micron": "MU",
                 "tsmc": "TSM", "gf": "GFS"}
# The same for suppliers and customers that are not listed on EDGAR: loose key -> the loose key they merge into.
# Foxconn is Hon Hai's trade name; Samsung's chips are sold by Samsung Electronics, whatever the 10-K calls it.
UNLISTED_ALIASES = {"samsung": "samsung electronics", "samsung semiconductor": "samsung electronics",
                    "foxconn technology group": "hon hai precision industry", "foxconn": "hon hai precision industry",
                    "ase": "advanced semiconductor engineering", "spil": "siliconware precision industries"}


# --- companies ---------------------------------------------------------------------------------

def strict_key(name: str) -> str:
    """'KLA CORP' = 'KLA Corporation'; 'Broadcom Inc.' != 'Broadcom Corporation'. Parenthesised parts are
    kept for subsidiaries ('Lam Research (Shanghai) Co., Ltd') by folding them in as plain words."""
    s = fold(name).lower().replace("&", " and ")
    s = re.sub(r"\s*/[a-z]{2}/?$", "", s)
    s = " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())
    # Every word of a trailing run of legal suffixes is spelled one way: 'Co., Ltd.' = 'Company Limited'.
    tail: list[str] = []
    while len(s.split()) > 1:
        form = next((k for k in SUFFIX_FORMS if s.endswith(" " + k)), None)
        if form:
            s, word = s[: -len(form) - 1], SUFFIX_FORMS[form]
        elif s.rsplit(" ", 1)[1] in LEGAL:
            s, word = s.rsplit(" ", 1)
        else:
            break
        tail.insert(0, word)
    return " ".join([s, *tail])


def loose_key(name: str) -> str:
    w = strict_key(name).split()
    while w and w[-1] in LEGAL:
        w.pop()
    return " ".join(w)


def legal_suffix(name: str) -> str:
    w = strict_key(name).split()
    return w[-1] if w and w[-1] in LEGAL else ""


@dataclass
class CompanyIndex:
    """Corpus filers first, then every listed company on EDGAR."""

    corpus: dict[str, dict]                     # ticker -> {cik, name}
    edgar: list[dict]                           # {cik, ticker, title}
    by_strict: dict[str, str] = field(default_factory=dict)
    by_loose: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    by_ticker: dict[str, str] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        # EDGAR first, so the corpus entries overwrite them.
        rows = [(str(e["cik"]), e["ticker"], e["title"]) for e in self.edgar] + \
               [(c["cik"], t, c["name"]) for t, c in self.corpus.items()]
        for cik, ticker, title in rows:
            key = f"company:{cik}"
            self.by_strict[strict_key(title)] = key
            if key not in self.by_loose[loose_key(title)]:
                self.by_loose[loose_key(title)].append(key)
            self.by_ticker.setdefault(ticker.lower(), key)
            self.names[key] = title
        for t, c in self.corpus.items():
            self.by_ticker[t.lower()] = f"company:{c['cik']}"
        self.corpus_keys = {f"company:{c['cik']}": t for t, c in self.corpus.items()}

    def resolve(self, name: str, is_subsidiary: bool = False) -> str | None:
        """An entity key for a listed company, or None."""
        hit = self._resolve(name, is_subsidiary)
        short = re.search(r"\(([^)]+)\)", name)
        if hit is None and short and not is_subsidiary:
            hit = self._resolve(re.sub(r"\s*\([^)]*\)", "", name), False) or self._resolve(short.group(1), False)
        return hit

    def _resolve(self, name: str, is_subsidiary: bool) -> str | None:
        sk, lk = strict_key(name), loose_key(name)
        if sk in self.by_strict:
            return self.by_strict[sk]
        if lk in BRAND_ALIASES and BRAND_ALIASES[lk].lower() in self.by_ticker:
            return self.by_ticker[BRAND_ALIASES[lk].lower()]
        # A bare ticker: any corpus ticker, but another EDGAR ticker only when it is also the first word of that
        # company's name ('ASML' -> ASML Holding N.V.). Short forms collide with other listings: 'GF' for
        # GlobalFoundries is the New Germany Fund's ticker.
        t = name.strip()
        if t.isupper() and len(t) <= 5 and t.lower() in self.by_ticker:
            key = self.by_ticker[t.lower()]
            if t in self.corpus or loose_key(self.names[key]).split()[:1] == [t.lower()]:
                return key
        cands = self.by_loose.get(lk, [])
        if not cands and len(lk.split()) >= 2:
            # 'MACOM Technology Solutions' for 'MACOM Technology Solutions Holdings, Inc.': a mention that is the
            # start of exactly one corpus name. Never the other way round, or 'Applied Materials Japan, Inc.'
            # would resolve to Applied Materials.
            cands = [k for k, t in self.corpus_keys.items()
                     if loose_key(self.names[k]).split()[:len(lk.split())] == lk.split()]
        if len(cands) == 1:
            key = cands[0]
            # A subsidiary with its own legal suffix is its own company ('Broadcom Corporation').
            if is_subsidiary and legal_suffix(name) and legal_suffix(name) != legal_suffix(self.names[key]):
                return None
            return key
        return None


def company_key(index: CompanyIndex, name: str, parent: str | None = None) -> str:
    """Listed company -> 'company:<cik>'; otherwise a name key. Subsidiary names are distinctive ('Applied
    Materials Netherlands B.V.'), and the same subsidiary is often the parent of others in Exhibit 21, so
    the key is not scoped to the parent: both roles must land on one entity."""
    hit = index.resolve(name, is_subsidiary=parent is not None)
    if hit and not (parent and hit == parent):
        return hit
    return f"company:name:{strict_key(name)}"


def unlisted_key(name: str) -> str:
    """The key for an unlisted company outside Exhibit 21: its loose name, after the alias list."""
    lk = loose_key(name)
    return f"company:name:{UNLISTED_ALIASES.get(lk, lk)}"


# --- people ------------------------------------------------------------------------------------

def looks_like_org(name: str) -> bool:
    """Company or group names that the extractor put in a person slot ('Emerson Electric Co.',
    'Messrs. Deitrich, El-Khoury, Kiddoo, ...')."""
    n = name.strip().lower()
    return bool(ORG_WORDS.search(name)) or n.startswith(("messrs", "the ")) or name.count(",") >= 2


DEGREES = re.compile(r",?\s*\b(ph\.?\s?d|m\.?\s?d|j\.?\s?d|m\.?\s?b\.?\s?a|c\.?\s?p\.?\s?a)\b\.?", re.IGNORECASE)
NICKNAMES = {
    "bill": "william", "will": "william", "jim": "james", "jimmy": "james", "bob": "robert", "rob": "robert",
    "bobby": "robert", "rick": "richard", "rich": "richard", "dick": "richard", "mike": "michael", "tom": "thomas",
    "dave": "david", "steve": "stephen", "sue": "susan", "drew": "andrew", "andy": "andrew", "chris": "christopher",
    "liz": "elizabeth", "beth": "elizabeth", "kathy": "katherine", "kate": "katherine", "ken": "kenneth",
    "joe": "joseph", "greg": "gregory", "tony": "anthony", "matt": "matthew", "dan": "daniel", "danny": "daniel",
    "ed": "edward", "ted": "edward", "jeff": "jeffrey", "sam": "samuel", "ron": "ronald", "don": "donald",
    "larry": "lawrence", "jerry": "gerald", "fred": "frederick", "pete": "peter", "nick": "nicholas",
    "ben": "benjamin", "charlie": "charles", "chuck": "charles", "hank": "henry", "jack": "john", "jon": "jonathan",
    "abhi": "abhijit", "hock": "hock",
}


def person_tokens(name: str) -> tuple[list[str], list[str]]:
    """('Dr. Lisa T. Su') -> (['lisa', 't'], ['su']); ('Aart J. de Geus') -> (['aart', 'j'], ['de', 'geus']);
    ('Henry Samueli, Ph.D.') -> (['henry'], ['samueli']); ('Andrew "Drew" C. Henry') -> (['andrew', 'c'], ['henry'])."""
    s = re.sub(r"[\"“”][^\"“”]*[\"“”]|\([^)]*\)", " ", name)   # quoted nicknames, parentheses
    s = DEGREES.sub(" ", s)
    s = fold(s).lower().replace("-", " ").replace("’", "'")
    toks = [t for t in re.findall(r"[a-z']+", s) if t not in HONORIFICS and t not in SUFFIXES]
    if not toks:
        return [], []
    i = len(toks) - 1
    while i > 0 and toks[i - 1] in {p.lower() for p in PARTICLES}:
        i -= 1
    return toks[:i], toks[i:]


def _given_compatible(a: str, b: str) -> bool:
    a, b = NICKNAMES.get(a, a), NICKNAMES.get(b, b)
    return a == b or (len(a) == 1 and b.startswith(a)) or (len(b) == 1 and a.startswith(b)) or \
        (min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)))


def names_compatible(a: list[str], b: list[str]) -> bool:
    """Given-name token lists; the first must agree, and so must a middle name both give."""
    if not a or not b:
        return False
    if not _given_compatible(a[0], b[0]):
        # 'J. Robert Anderson' ~ 'Robert Anderson' ~ 'James Robert Anderson': a leading initial may be
        # dropped when the next name agrees.
        a2, b2 = (a[1:], b) if len(a[0]) == 1 and len(a) > 1 else (a, b[1:]) if len(b[0]) == 1 and len(b) > 1 else (a, b)
        return (a2, b2) != (a, b) and names_compatible(a2, b2)
    if len(a) > 1 and len(b) > 1:
        return _given_compatible(a[1], b[1])
    return True


@dataclass
class Mention:
    name: str
    filer: str            # ticker whose document it came from
    companies: set[str]   # entity keys it is linked to


def resolve_people(mentions: list[Mention]) -> list[int]:
    """Cluster id per mention.

    Full names in a surname block are merged pairwise, but two groups join only if every pair of full names
    across them is compatible, so 'Gregory D. Smith' and 'Gregory S. Smith' can't meet through 'Gregory
    Smith'. Then mentions without a given name ('Mr. Wallace', 'Ms. Miller Boise') join a group when exactly
    one group in the same filer's documents fits: same surname, or ending in the mention's words."""
    toks = [person_tokens(m.name) for m in mentions]
    cluster = list(range(len(mentions)))
    groups: dict[int, list[int]] = {i: [i] for i in range(len(mentions))}

    def join(a: int, b: int) -> None:
        ca, cb = cluster[a], cluster[b]
        if ca == cb:
            return
        for i in groups[cb]:
            cluster[i] = ca
        groups[ca] += groups.pop(cb)

    def can_join(a: int, b: int) -> bool:
        fa = [i for i in groups[cluster[a]] if toks[i][0]]
        fb = [i for i in groups[cluster[b]] if toks[i][0]]
        return all(names_compatible(toks[i][0], toks[j][0]) for i in fa for j in fb)

    honorific = [bool(re.match(r"\s*(mr|mrs|ms|miss|dr|prof)\b", m.name, re.IGNORECASE)) for m in mentions]
    blocks = defaultdict(list)
    for i, (_, sur) in enumerate(toks):
        if sur:
            blocks[sur[-1]].append(i)
    for idx in blocks.values():
        def surname_part(i: int, idx: list[int] = idx) -> bool:
            """'Ms. Miller Boise': an honorific and one given word that another name in the block has as a
            later given word ('April Miller Boise'). Treated as surname-only, matched by its ending."""
            g = toks[i][0]
            return honorific[i] and len(g) == 1 and len(g[0]) > 1 and any(g[0] in toks[j][0][1:] for j in idx)

        full = [i for i in idx if toks[i][0] and not surname_part(i)]
        for x in range(len(full)):
            for y in range(x + 1, len(full)):
                i, j = full[x], full[y]
                if toks[i][1] == toks[j][1] and names_compatible(toks[i][0], toks[j][0]) and can_join(i, j):
                    join(i, j)
        for i in idx:
            if i in full:
                continue
            words = toks[i][0] + toks[i][1]
            cands = {cluster[j] for j in full if mentions[j].filer == mentions[i].filer
                     and (toks[j][0] + toks[j][1])[-len(words):] == words}
            if len(cands) == 1:
                join(i, groups[cands.pop()][0])
    return cluster


def canonical_name(names: list[str]) -> str:
    """The most frequent full name, longest first among ties."""
    counts = defaultdict(int)
    for n in names:
        if person_tokens(n)[0]:
            counts[" ".join(n.split())] += 1
    if not counts:
        return max(names, key=len)
    return max(counts, key=lambda n: (counts[n], len(n)))
