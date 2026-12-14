"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Explainer } from "@/lib/api";
import { fmt, highlight } from "@/lib/text";
import { Anatomy, Cleaning, Methods, Passages, Scores, Tokens, ToolSequence, WindowVsFound } from "./diagrams";
import RecallChart from "./RecallChart";

function Section({ n, title, children, tryHref, tryLabel }: { n: number; title: string; children: React.ReactNode; tryHref?: string; tryLabel?: string }) {
  return (
    <section className="sec" id={"s" + n}>
      <h2>
        <span className="stepn">{n}</span>
        {title}
      </h2>
      {children}
      {tryHref && (
        <p className="try">
          <Link className="link" href={tryHref}>
            Try it: {tryLabel} →
          </Link>
        </p>
      )}
    </section>
  );
}

/** The writeup. Every figure and diagram is drawn from /api/explainer. */
export default function HowItWorks() {
  const [e, setE] = useState<Explainer | null>(null);
  const [down, setDown] = useState(false);
  useEffect(() => {
    api.explainer().then(setE, () => setDown(true));
  }, []);

  const back = (
    <Link className="link" href="/">
      ← Back to the assembler
    </Link>
  );
  if (down)
    return (
      <div className="page article">
        {back}
        <p className="notice err">The API is not reachable at localhost:8000, so the figures for this page cannot be loaded.</p>
      </div>
    );
  if (!e) return <div className="page article">{back}</div>;

  const found = e.window.found.map((f) => f.tokens);
  const all = e.cleaning.all;
  const order = e.methods.methods[0];
  const best = e.methods.methods[1];
  const biggest = Math.max(...order.docs.map((x) => x.n));
  const t = e.tools;
  const o = e.outcome;
  const series = Object.fromEntries(o.sweep.series.map((s) => [s.id, s.points]));
  const at = (id: string, budget: number) => Math.round(100 * (series[id].find((p) => p.budget === budget)?.recall ?? 0));

  return (
    <div className="page article">
      {back}
      <h1 className="title" style={{ marginTop: 14 }}>
        How the Dynamic Context Assembler works
      </h1>
      <p className="lede">
        A walk through one request, from a question to the text a model actually reads. Every number and diagram on this page is computed from the {e.window.found.length} sample questions and {all.pages} web pages
        loaded in the app.{" "}
        <Link className="link" href="/demo">
          Watch the 52-second demo video →
        </Link>
      </p>

      <Section n={1} title="The window is smaller than the search results" tryHref="/?q=0" tryLabel="drag the window size on this question">
        <p>
          A language model reads a fixed amount of text per request, called its context window. Here the window is {fmt(e.window.budget)} tokens. For &ldquo;{e.window.question}&rdquo; the search returned{" "}
          {fmt(found[0])} tokens of page text. Across the sample questions it returns between {fmt(Math.min(...found))} and {fmt(Math.max(...found))}.
        </p>
        <p>So for most questions something has to be left out. The assembler is the part that decides what.</p>
        <WindowVsFound d={e.window} />
      </Section>

      <Section n={2} title="What a token is">
        <p>
          Before a model sees text, the text is cut into tokens: common words are one token, rarer words are split into pieces, and punctuation and digits get their own. Limits and prices are counted in tokens,
          not words, so the assembler measures everything in tokens with the same tokenizer the model uses (o200k_base).
        </p>
        <Tokens d={e.token} />
      </Section>

      <Section n={3} title="From a web page to readable text">
        <p>
          The search results are archived web pages, and most of a web page is markup, scripts and navigation. Across the {all.pages} pages, {fmt(all.html)} tokens of HTML become {fmt(all.text)} tokens of
          readable text, which is {((100 * all.text) / all.html).toFixed(1)}%. {all.empty} pages yield no readable text at all, yet they still came back as search results.
        </p>
        <Cleaning d={e.cleaning} />
        <p>The text is then cut into passages of about 220 tokens, so that a relevant paragraph can be chosen without taking the whole page.</p>
      </Section>

      <Section n={4} title="What competes for the window" tryHref="/?q=0" tryLabel="see this breakdown update live">
        <p>
          Pages are not the only thing in a request. Room has to be kept empty for the model&apos;s answer, the instructions and the question are always sent, and each lookup tool the model may use has to be
          described to it. Those come out first. What remains is the room for pages.
        </p>
        <Anatomy d={e.anatomy} />
        <p>If the first three alone exceed the window, the assembler refuses to build a request. It never quietly cuts the instructions to make things fit.</p>
      </Section>

      <Section n={5} title="Scoring pages against the question">
        <p>
          To decide which pages deserve the room, each one gets a match score: how many of the question&apos;s words it contains, with rare words counting for more and long pages discounted. The method is called
          BM25. It compares words, not meaning.
        </p>
        <Scores d={e.scores} />
        <p>
          That limitation shows in the list. A page about the following year&apos;s winner shares almost every word with the question and scores {e.scores.pages.find((p) => p.misleading)?.score.toFixed(1)}, close to
          the pages that answer it.
        </p>
      </Section>

      <Section n={6} title="Four ways to fill the room" tryHref="/?q=6&budget=8192&strategy=order" tryLabel="switch between the four methods on this question">
        <p>Given scores and a limited room, there is more than one way to choose.</p>
        <ul className="plainlist">
          {e.methods.methods.map((m) => (
            <li key={m.id}>
              <b>{m.name}.</b> {m.desc}
            </li>
          ))}
        </ul>
        <Methods d={e.methods} />
        <p>
          Taking pages in search order spends {fmt(order.docTokens)} of the {fmt(e.methods.room)} tokens on the first result, a {fmt(biggest)}-token list that the search returned three times. The two short pages
          about the film never get in. Ranking by match score puts those two in instead, for {fmt(best.docTokens)} tokens.
        </p>
      </Section>

      <Section n={7} title="Whole pages or passages" tryHref="/?q=0&unit=passage" tryLabel="switch this question to passages">
        <p>
          A whole page is all or nothing. Cut into passages, its relevant part can go in alone. The {all.pages} pages make {fmt(e.passages.total)} passages, with a median of {e.passages.median} tokens.
        </p>
        <Passages d={e.passages} />
      </Section>

      <Section n={8} title="When the pages do not have the answer" tryHref="/?q=4&tools=none" tryLabel="take the tools away from this question">
        <p>
          For {t.noPageAnswers} of the {t.questions} sample questions, no retrieved page states the answer, and {t.needsTool} need at least one fact the pages lack. A bigger window does not help, because the fact is
          not there to include.
        </p>
        <p>
          Lookup tools cover that gap. The model is told about five tools that query a table of Oscar winners and nominees. Describing them costs {fmt(t.schemaTokens)} tokens in every request, used or not, and
          each result costs more tokens in a follow-up request.
        </p>
        <ToolSequence d={t} />
        <p>If a tool&apos;s result would not fit in what is left of the window, the assembler sends the model a short error instead, so the request still stays inside the budget.</p>
      </Section>

      <Section n={9} title="Does the method matter?" tryHref="/?q=6&tools=none" tryLabel="see the misleading page get selected">
        <p>
          To compare methods without paying for a model, the app checks whether the facts each answer needs made it into the window. With passages and a {fmt(2048)}-token window, best match first keeps{" "}
          {at("bm25", 2048)}% of that evidence and search order keeps {at("order", 2048)}%.
        </p>
        <RecallChart sweep={o.sweep} />
        <p>
          The more elaborate methods add nothing here: best match per token and best combination land on the same line as plain best match first. Two smaller things matter more. {o.duplicates} of the{" "}
          {o.results} search results are duplicates of an earlier one, and {o.empty} are empty.
        </p>
        <p>And better ranking can do harm. For &ldquo;{o.misleading.question}&rdquo; the correct answer is: {o.misleading.reference} The top-ranked page says this:</p>
        <blockquote>
          {highlight(o.misleading.excerpt, [[new RegExp(o.misleading.re, "i"), "bad", 1]])}
          <cite>{o.misleading.title}</cite>
        </blockquote>
        <p>A model given only that page would likely answer &ldquo;{o.misleading.answer}&rdquo;. The lookup tool is what corrects it.</p>
      </Section>

      <section className="sec">
        <h2>What the assembler guarantees</h2>
        <ul className="plainlist">
          <li>The request, recounted after it is built, never exceeds the window.</li>
          <li>Required content is never cut. If it does not fit, the request fails and says so.</li>
          <li>The label on each source and the result of each tool call are charged against the window like everything else.</li>
          <li>Every item ends up kept or left out, with a recorded reason.</li>
        </ul>
        <h2 style={{ marginTop: 28 }}>What is not built yet</h2>
        <ul className="plainlist">
          <li>Model answers are shown next to the reference answer but are not graded.</li>
          <li>A question you type yourself searches only the {all.pages} pages already loaded.</li>
          <li>Each passage carries its own source label, so a page cut into passages pays for its address many times.</li>
        </ul>
      </section>

      <footer className="foot">{back}</footer>
    </div>
  );
}
