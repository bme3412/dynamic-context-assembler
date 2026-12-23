import type { ModeKey } from "./api";

/** Five of the supply and geography questions (all from the dev set), one for each part of the story. The
 * captions and the one-line reasons are written by hand from the stored results; the answers, chains and scores
 * shown beside them come from the API, so they can't drift from what was measured. */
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
    id: "s025",
    label: "Everyone gets it",
    kicker: "Example 1 · 1 link from each company",
    caption: "Each company’s 10-K names its foundries and memory suppliers. All three methods find the three suppliers NVIDIA and Qualcomm share.",
    why: {
      rag: "Search found the passages of both 10-Ks that name their suppliers.",
      graph: "The question names both companies, so the walk started from each and collected their supplier links.",
      sql: "One join: suppliers with a link to NVIDIA and a link to Qualcomm.",
    },
  },
  {
    id: "s028",
    label: "Needs 2 links",
    kicker: "Example 2 · 2 links",
    caption:
      "No single passage says this. The answer joins Skyworks’ 10-K (its competitors) with four other companies’ lists of subsidiaries (their Exhibit 21). Text search read 10 passages and none of those four lists was among them. The graph connects the filings.",
    why: {
      rag: "Half its passages were Skyworks’ own; the subsidiary lists it read belonged to other companies, none of the four.",
      graph: "The walk collects each competitor’s subsidiaries, so all four answers were in its facts. It added Broadcom as well.",
      sql: "Two joins: Skyworks’ competitors, then their subsidiaries in China.",
    },
  },
  {
    id: "s009",
    label: "Nowhere to start",
    kicker: "Example 3 · 1 link",
    caption:
      "Walking the graph starts from the companies a question names, and only from the 26 that file here. Samsung isn’t one of them, so the walk collected no facts. SQL reads the same supply links from the other end.",
    why: {
      rag: "It found Lattice’s and NVIDIA’s sentences about Samsung, not AMD’s or Qualcomm’s.",
      graph: "No facts at all. The model named Micron anyway, which isn’t in the answer key.",
      sql: "One join over the supply links, matching Samsung by name.",
    },
  },
  {
    id: "s021",
    label: "Only SQL completes the join",
    kicker: "Example 4 · 2 links",
    caption:
      "Walking the graph collects NVIDIA’s own links and its competitors’ boards and subsidiaries, but not the competitors’ suppliers. TSMC’s links to AMD, Broadcom, Intel and Qualcomm were never among its facts. SQL’s join reached all four.",
    why: {
      rag: "It found AMD and Intel, missed Broadcom and Qualcomm, and added Samsung, which NVIDIA names as a supplier.",
      graph: "Only NVIDIA’s own link to TSMC was among its facts, so it answered that the facts don’t say.",
      sql: "One query: NVIDIA’s competitors that have a supply link from TSMC.",
    },
  },
  {
    id: "s014",
    label: "SQL’s silent bug",
    kicker: "Example 5 · 1 link",
    caption:
      "The query kept only supply links whose kind is components, materials or services. Both of Micron’s links are of kind memory, so Postgres returned no rows, and nothing flags an empty answer as an error.",
    why: {
      rag: "Most of its passages came from Micron’s own filings, and none of them says who buys from Micron.",
      graph: "The walk started at Micron and found both links among its facts.",
      sql: "Its filter on kind left out memory, the kind of both links: 0 rows.",
    },
  },
];
