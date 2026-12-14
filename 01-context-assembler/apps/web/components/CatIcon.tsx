/** A coloured square with a glyph for what the item does: instructions, tools, pages, or room for the answer. */
const PATHS: Record<string, string[]> = {
  // speech bubble: instructions and the question
  prompt: ["M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"],
  // wrench: tools the model may call
  tool: ["M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"],
  // page with lines: retrieved web pages
  doc: ["M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z", "M14 2v4a2 2 0 0 0 2 2h4", "M16 13H8", "M16 17H8"],
  // arrow into a tray: a result that came back from a tool
  result: ["M12 15V3", "m7 10 5 5 5-5", "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"],
  // turn arrow: the model's own earlier requests
  turn: ["m15 10 5 5-5 5", "M4 4v7a4 4 0 0 0 4 4h12"],
  // pen: room kept for the model to write its answer
  reply: ["M12 20h9", "M16.38 3.62a1 1 0 0 1 3 3L7.37 18.64a2 2 0 0 1-.86.5l-2.87.84a.5.5 0 0 1-.62-.62l.84-2.87a2 2 0 0 1 .5-.86z"],
};

export default function CatIcon({ cat }: { cat: string }) {
  return (
    <span className={"cat c-" + cat} aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
        {(PATHS[cat] ?? []).map((d) => (
          <path key={d} d={d} />
        ))}
      </svg>
    </span>
  );
}
