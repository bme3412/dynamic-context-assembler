import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Demo video · Dynamic Context Assembler" };

export default function Page() {
  return (
    <div className="page article" style={{ maxWidth: 1040 }}>
      <Link className="link" href="/">
        ← Back to the assembler
      </Link>
      <h1 className="title" style={{ marginTop: 14 }}>
        Demo videos
      </h1>
      <h2 className="vidh">Demo 1: what fits in a small window</h2>
      <p className="lede">
        One real run of the assembler in 52 seconds, drawn to scale. A question brings back five web pages, the window has room for three, and you see which two are left out and why. There is no sound.
      </p>
      <video className="demo" controls playsInline preload="metadata" poster="/demo-poster.jpg">
        <source src="/demo.mp4" type="video/mp4" />
      </video>
      <p className="caption">
        Every number in the film is read from a captured run of this app&apos;s own API, for the question &ldquo;Which movie won the Oscar for Best Visual Effects in 2021?&rdquo; at a 4,096-token window.
      </p>

      <h2 className="vidh">Demo 2: what each step of an agent carries</h2>
      <p className="lede">
        One long task, run two ways, in 60 seconds. With every page loaded, each of the agent&apos;s 28 steps reads the whole window again. With no pages loaded up front, the same task reads 30 times less.
        There is no sound.
      </p>
      <video className="demo" controls playsInline preload="metadata" poster="/demo-agent-poster.jpg">
        <source src="/demo-agent.mp4" type="video/mp4" />
      </video>
      <p className="caption">
        Every number in the film is read from the recorded runs shown in Demo 2: one run of each kind on gpt-4.1-mini. Another run can take different steps and give different answers.
      </p>
      <p style={{ marginTop: 18 }}>
        <Link className="link" href="/?demo=1&q=0">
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
      </p>
    </div>
  );
}
