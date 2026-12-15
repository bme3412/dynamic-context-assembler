import type { Metadata } from "next";
import BenchmarkView from "@/components/Benchmark";

export const metadata: Metadata = { title: "Benchmark · Hybrid Reranking Search" };

export default function Page() {
  return <BenchmarkView />;
}
