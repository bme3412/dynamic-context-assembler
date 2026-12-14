import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Start here · Dynamic Context Assembler",
};

const SRC = {
  anthropic: {
    href: "https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents",
    title: "Effective context engineering for AI agents",
    by: "Anthropic Applied AI team",
    date: "Sep 29, 2025",
  },
  chroma: {
    href: "https://www.trychroma.com/research/context-rot",
    title: "Context Rot: How Increasing Input Tokens Impacts LLM Performance",
    by: "Kelly Hong, Anton Troynikov and Jeff Huber, Chroma",
    date: "Jul 14, 2025",
  },
  langchain: {
    href: "https://www.langchain.com/blog/context-engineering-for-agents",
    title: "Context Engineering",
    by: "The LangChain Team",
    date: "Jul 2, 2025",
  },
  manus: {
    href: "https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus",
    title: "Context Engineering for AI Agents: Lessons from Building Manus",
    by: "Yichao ‘Peak’ Ji, Manus",
    date: "Jul 18, 2025",
  },
  breunig: {
    href: "https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html",
    title: "How Long Contexts Fail",
    by: "Drew Breunig",
    date: "Jun 22, 2025",
  },
  willison: {
    href: "https://simonwillison.net/2025/Jun/27/context-engineering/",
    title: "Context engineering",
    by: "Simon Willison, quoting Andrej Karpathy and Tobi Lütke",
    date: "Jun 27, 2025",
  },
} as const;

type Key = keyof typeof SRC;

function Quote({ from, who, children }: { from: Key; who?: string; children: React.ReactNode }) {
  const s = SRC[from];
  return (
    <blockquote>
      “{children}”
      <cite>
        {who ? who + ", in " : ""}
        <a href={s.href} target="_blank" rel="noreferrer">
          {s.title}
        </a>
        {who ? "" : ` · ${s.by}`} · {s.date}
      </cite>
    </blockquote>
  );
}

export default function Page() {
  return (
    <div className="page article">
      <Link className="link" href="/">
        ← Back to the assembler
      </Link>
      <h1 className="title" style={{ marginTop: 14 }}>
        Start here
      </h1>
      <p className="lede">
        A dynamic context assembler is the code that builds each request to a language model. It is handed more material than the request should carry, and it decides what goes in, in what order, and
        what is left out.
      </p>

      <section className="sec">
        <h2>What it is</h2>
        <p>
          Every request to a model is one block of text: instructions, descriptions of the tools the model may call, documents a search brought back, earlier turns of the conversation, and the results
          of earlier tool calls. Each piece has a cost, counted in tokens, and the request has a budget.
        </p>
        <p>The assembler sits between the application and the model and does three things:</p>
        <ul className="plainlist">
          <li>
            <b>Counts.</b> It measures what every candidate piece costs.
          </li>
          <li>
            <b>Chooses.</b> It keeps what is required, then fills the remaining room with the pieces most useful for this question.
          </li>
          <li>
            <b>Records.</b> It writes down each decision and the reason, so a wrong answer can be traced back to what the model was and was not shown.
          </li>
        </ul>
        <p>
          It is dynamic because the choice is made again for every request. A fixed prompt template sends the same things each time; the assembler sends what this question and this budget call for.
        </p>
        <p>“Dynamic context assembler” is this project’s name for that component. The practice it belongs to is widely called context engineering, a term that took hold in mid-2025:</p>
        <Quote from="willison" who="Andrej Karpathy">
          context engineering is the delicate art and science of filling the context window with just the right information for the next step.
        </Quote>
        <Quote from="anthropic">Context engineering refers to the set of strategies for curating and maintaining the optimal set of tokens (information) during LLM inference</Quote>
      </section>

      <section className="sec">
        <h2>Why it is useful</h2>

        <p>
          <b>More text does not mean a better answer.</b> Chroma tested 18 models on simple tasks while making the input longer, and found the same direction in every experiment.
        </p>
        <Quote from="chroma">Across all experiments, model performance consistently degrades with increasing input length.</Quote>
        <Quote from="anthropic">Context, therefore, must be treated as a finite resource with diminishing marginal returns.</Quote>

        <p>
          <b>Irrelevant text does harm.</b> A passage that looks related but answers a different question pulls the model toward the wrong answer.
        </p>
        <Quote from="chroma">Even a single distractor reduces performance relative to the baseline (needle only)</Quote>
        <Quote from="breunig">Context Confusion is when superfluous content in the context is used by the model to generate a low-quality response.</Quote>

        <p>
          <b>Bigger windows do not make the problem go away.</b> Windows of a million tokens exist, and the first demo here uses a deliberately small one so the trade-offs are easy to see. The same
          decisions still have to be made at any size.
        </p>
        <Quote from="anthropic">context windows of all sizes will be subject to context pollution and information relevance concerns</Quote>
        <Quote from="breunig">But in reality, longer contexts do not generate better responses.</Quote>

        <p>
          <b>What the model reads is most of the bill.</b> An agent re-reads its growing context on every step, so input tokens dwarf output tokens.
        </p>
        <Quote from="manus">In Manus, for example, the average input-to-output token ratio is around 100:1.</Quote>

        <p>Put together, the aim is not to fill the window but to send as little as will do the job:</p>
        <Quote from="anthropic">good context engineering means finding the smallest possible set of high-signal tokens that maximize the likelihood of some desired outcome.</Quote>
      </section>

      <section className="sec">
        <h2>What the sources recommend, and what this app shows</h2>
        <p>LangChain groups the techniques into four. The two demos on this site cover the second and third.</p>
        <table className="plain" style={{ marginTop: 14 }}>
          <thead>
            <tr>
              <th>Technique</th>
              <th>LangChain’s definition</th>
              <th>In this app</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                <b>Write</b>
              </td>
              <td>“saving it outside the context window”</td>
              <td>Not shown yet</td>
            </tr>
            <tr>
              <td>
                <b>Select</b>
              </td>
              <td>“pulling it into the context window”</td>
              <td>Demo 1: which pages and tools go into a small, fixed window. Demo 2: an agent that fetches text only when a step needs it</td>
            </tr>
            <tr>
              <td>
                <b>Compress</b>
              </td>
              <td>“retaining only the tokens required to perform a task”</td>
              <td>Demo 2: large tool results are cut to a one-line digest once they have been read</td>
            </tr>
            <tr>
              <td>
                <b>Isolate</b>
              </td>
              <td>“splitting it up”</td>
              <td>Not shown yet</td>
            </tr>
          </tbody>
        </table>
        <p className="caption">
          Definitions quoted from{" "}
          <a href={SRC.langchain.href} target="_blank" rel="noreferrer">
            {SRC.langchain.title}
          </a>{" "}
          · {SRC.langchain.by} · {SRC.langchain.date}.
        </p>
        <p className="try">
          <Link className="link" href="/?demo=1">
            Open Demo 1 →
          </Link>
          {"  ·  "}
          <Link className="link" href="/?demo=2">
            Open Demo 2 →
          </Link>
          {"  ·  "}
          <Link className="link" href="/how-it-works">
            Read how it works →
          </Link>
          {"  ·  "}
          <Link className="link" href="/demo">
            Watch the demo video →
          </Link>
        </p>
      </section>

      <section className="sec">
        <h2>Sources</h2>
        <ul className="plainlist">
          {(Object.keys(SRC) as Key[]).map((k) => (
            <li key={k}>
              <a href={SRC[k].href} target="_blank" rel="noreferrer">
                {SRC[k].title}
              </a>
              . {SRC[k].by}. {SRC[k].date}.
            </li>
          ))}
        </ul>
        <p className="caption">Quotations are short excerpts from the linked pages, checked against the originals in December 2026. Some are parts of longer sentences.</p>
      </section>
    </div>
  );
}
