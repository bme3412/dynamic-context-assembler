import type { ModeKey } from "./api";

/** Five questions from the 71, one for each part of the story. The captions and the one-line reasons are
 * written by hand from the stored results; the answers, chains and scores shown beside them come from the
 * API, so they can't drift from what was measured. */
export interface Example {
  id: string;
  label: string;
  kicker: string;
  caption: string;
  why: Record<ModeKey, string>;
  noChain?: string; // shown when the graph holds no chain for the answer
}

export const EXAMPLES: Example[] = [
  {
    id: "q004",
    label: "Everyone gets it",
    kicker: "Example 1 · 1 link",
    caption: "One fact, stated in one place: Broadcom’s proxy statement lists its board. All three methods find all nine directors.",
    why: {
      rag: "One passage of Broadcom’s proxy lists the whole board, and search found it.",
      graph: "Each director has one edge to Broadcom; the model read them off the facts it was given.",
      sql: "One join: everyone with a director edge to Broadcom.",
    },
  },
  {
    id: "q052",
    label: "Needs 3 links",
    kicker: "Example 2 · 3 links",
    caption:
      "No single passage says this. The answer joins KLA’s 10-K (its competitors), Applied Materials’ proxy (its board) and two more companies’ proxies (their boards). Text search reads 10 passages from one search, all of them from KLA. The graph connects the four filings.",
    why: {
      rag: "All 10 passages came from KLA’s own proxy. It found KLA’s CEO on Marvell’s board and answered with him.",
      graph: "Given the facts within 3 links of KLA, the model traced both chains.",
      sql: "Three joins in one query: KLA’s competitors, their directors, and those directors’ other boards.",
    },
  },
  {
    id: "q063",
    label: "Not in the graph",
    kicker: "Example 3 · a fact the graph doesn’t hold",
    caption:
      "The graph holds only the relations it was built to extract: boards, officers, subsidiaries, competitors, customers, suppliers and auditors. A pay consultant isn’t one of them, so only text search can answer.",
    why: {
      rag: "One sentence of AMD’s proxy says the Compensation Committee retained Compensia as its compensation consultant.",
      graph: "None of the facts around AMD is about consultants. The model said so rather than guess.",
      sql: "No edge type fits the question; its query returned nothing.",
    },
    noChain: "There is no chain to draw: consultants aren’t a relation in the graph.",
  },
  {
    id: "q045",
    label: "Only SQL completes the join",
    kicker: "Example 4 · 3 links",
    caption:
      "Walking the graph put every fact the answer needs in front of the model: Gavrielov’s seat on Cadence’s board, and Cadence’s UK subsidiaries. It listed Cadence as a company with a UK subsidiary, then never matched Gavrielov to it. SQL’s join did.",
    why: {
      rag: "It found NXP’s directors and NXP’s own UK subsidiaries, but nothing about other companies’ boards.",
      graph: "The facts were all there. Joining across hundreds of lines of them is where the model failed.",
      sql: "A recursive query over subsidiaries, joined to the other boards of NXP’s directors.",
    },
  },
  {
    id: "q012",
    label: "SQL’s silent bug",
    kicker: "Example 5 · 1 link",
    caption:
      "A missing pair of brackets. The query asked for Lam’s officers with a CEO title, OR anyone with “CEO” in their title. Postgres ran it without complaint and returned every CEO in the corpus. Nothing flags the error, so nothing retries it.",
    why: {
      rag: "Lam’s 10-K names him in its list of executive officers.",
      graph: "One officer edge with the CEO title.",
      sql: "The OR escaped the filter on Lam: one row for every CEO in the corpus.",
    },
  },
];
