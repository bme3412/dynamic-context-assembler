import type { Metadata } from "next";
import Results from "@/components/Results";

export const metadata: Metadata = { title: "Results · GraphRAG over SEC filings" };

export default function Page() {
  return <Results />;
}
