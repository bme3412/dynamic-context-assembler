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
        Demo video
      </h1>
      <p className="lede">
        One real run of the assembler in 52 seconds, drawn to scale. A question brings back five web pages, the window has room for three, and you see which two are left out and why. There is no sound.
      </p>
      <video className="demo" controls playsInline preload="metadata" poster="/demo-poster.jpg">
        <source src="/demo.mp4" type="video/mp4" />
      </video>
      <p className="caption">
        Every number in the film is read from a captured run of this app&apos;s own API, for the question &ldquo;Which movie won the Oscar for Best Visual Effects in 2021?&rdquo; at a 4,096-token window.
      </p>
      <p style={{ marginTop: 18 }}>
        <Link className="link" href="/?q=0">
          Try the same question yourself →
        </Link>
        {"  ·  "}
        <Link className="link" href="/how-it-works">
          Read how it works →
        </Link>
      </p>
    </div>
  );
}
