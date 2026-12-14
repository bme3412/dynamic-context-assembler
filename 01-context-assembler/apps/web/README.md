# Cutaway web

Next.js front end for the Cutaway API. It holds no selection logic: every number on screen comes from the Python backend.

```bash
npm install
npm run dev        # http://localhost:3000, expects the API on http://localhost:8000
```

Set `NEXT_PUBLIC_API_URL` to point at a different API.

The page is one column in four numbered steps: Question, Context window, Answer, Every decision.

- `components/App.tsx`: the page and its state. Accepts `?q=&budget=&strategy=&unit=&tools=` to open a specific situation
- `components/AskBox.tsx`: step 1, the question (pick a sample or type one)
- `components/ContextWindow.tsx`: step 2, the budget slider, the window bar, and the Advanced disclosure (strategy, unit, tools, reply reservation, compare, request, evidence check)
- `components/Answer.tsx`: step 3, the model's answer, its sources and the one-line evidence check
- `components/Decisions.tsx`: step 4, everything kept and left out, with a reason per row
- `components/HowItWorks.tsx` and `components/diagrams/`: the `/how-it-works` writeup and its eight diagrams
- `components/RecallChart.tsx`: the evidence-by-window-size line chart, shared by both pages
- `components/DataView.tsx`: the underlying tables, reached from the footer
- `components/Reader.tsx`: a page's full extracted text
- `lib/api.ts`: typed API client
- `app/globals.css`: styles (light theme; the context bar is the only coloured element)
