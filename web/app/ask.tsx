"use client";

import { useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { askQuestion, type Citation, type Final, type Source } from "@/lib/ask-stream";

const EXAMPLES = [
  "Can my landlord keep my deposit for normal wear and tear?",
  "How warm does my apartment have to be at night in winter?",
  "Do I have to pay the broker's fee if the landlord hired the broker?",
  "Can my landlord stop me from having a roommate?",
  "My landlord wants to raise my rent 15% at renewal. Is there a limit?",
];

type Phase = "idle" | "searching" | "writing" | "done" | "error";

// Turn "[1]" markers into links to the matching source card.
function linkCitations(text: string) {
  return text.replace(/\[(\d+)\]/g, (_, n) => `[\\[${n}\\]](#source-${n})`);
}

export default function Ask() {
  const [question, setQuestion] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [sources, setSources] = useState<Source[]>([]);
  const [draft, setDraft] = useState("");
  const [final, setFinal] = useState<Final | null>(null);
  const [error, setError] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  const busy = phase === "searching" || phase === "writing";

  async function submit(q: string) {
    const text = q.trim();
    if (text.length < 5 || busy) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setQuestion(text);
    setPhase("searching");
    setSources([]);
    setDraft("");
    setFinal(null);
    setError("");
    await askQuestion(
      text,
      {
        onSources: (s) => { setSources(s); setPhase("writing"); },
        onDelta: (t) => setDraft((d) => d + t),
        onFinal: (f) => { setFinal(f); setPhase("done"); },
        onError: (m) => { setError(m); setPhase("error"); },
      },
      controller.signal,
    );
  }

  const answerText = final ? linkCitations(final.text) : draft;
  const cited = new Set(final?.citations.map((c) => c.url));
  const alsoSearched = sources.filter((s) => !cited.has(s.url));

  return (
    <div className="flex flex-col gap-8">
      <form
        onSubmit={(e) => { e.preventDefault(); submit(question); }}
        className="flex flex-col gap-3"
      >
        <label htmlFor="question" className="text-sm font-medium text-muted">
          Your question
        </label>
        <textarea
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(question); }
          }}
          maxLength={500}
          rows={3}
          placeholder="e.g. My landlord hasn't returned my deposit after three weeks. What are my rights?"
          className="w-full resize-y rounded-lg border border-line bg-surface p-3 text-base leading-relaxed
                     placeholder:text-muted/70 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/30"
        />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-muted tabular-nums">{question.length}/500</span>
          <button
            type="submit"
            disabled={busy || question.trim().length < 5}
            className="rounded-lg bg-accent px-5 py-2 text-sm font-semibold text-on-accent transition
                       hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? "Answering…" : "Ask"}
          </button>
        </div>
        {phase === "idle" && (
          <div className="flex flex-col gap-2 pt-2">
            <span className="text-xs font-medium uppercase tracking-wide text-muted">Try one</span>
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => submit(ex)}
                  className="rounded-full border border-line bg-surface px-3 py-1.5 text-left text-sm
                             transition hover:border-accent hover:text-accent"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}
      </form>

      <div aria-live="polite" className="flex flex-col gap-6">
        {phase === "searching" && <Status text="Searching New York and NYC law…" />}
        {phase === "writing" && !draft && <Status text={`Found ${sources.length} relevant sections. Writing the answer…`} />}

        {error && (
          <p role="alert" className="rounded-lg border border-warn/40 bg-warn/10 p-4 text-sm">{error}</p>
        )}

        {answerText && (
          <article className="answer rounded-xl border border-line bg-surface p-5 sm:p-6">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{answerText}</ReactMarkdown>
          </article>
        )}

        {final && final.citations.length > 0 && <Sources citations={final.citations} />}

        {final && alsoSearched.length > 0 && (
          <details className="text-sm text-muted">
            <summary className="cursor-pointer select-none">Also searched ({alsoSearched.length} sections not cited)</summary>
            <ul className="mt-2 list-disc pl-5">
              {alsoSearched.map((s) => (
                <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer" className="hover:underline">{s.title}</a></li>
              ))}
            </ul>
          </details>
        )}

        {final && (
          <p className="text-xs text-muted">
            Legal information, not legal advice. For your situation, contact a tenant attorney or call 311.
            {" "}This answer cost about ${final.cost_usd.toFixed(3)} to generate.
          </p>
        )}
      </div>
    </div>
  );
}

function Status({ text }: { text: string }) {
  return (
    <p className="flex items-center gap-2 text-sm text-muted">
      <span className="h-2 w-2 animate-pulse rounded-full bg-accent" aria-hidden />
      {text}
    </p>
  );
}

function Sources({ citations }: { citations: Citation[] }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">Sources</h2>
      <ol className="flex flex-col gap-3">
        {citations.map((c, i) => (
          <li key={c.url} id={`source-${i + 1}`} className="scroll-mt-6 rounded-lg border border-line bg-surface p-4 target:border-accent">
            <a href={c.url} target="_blank" rel="noreferrer" className="font-medium text-accent hover:underline">
              [{i + 1}] {c.title}
            </a>
            <blockquote className="mt-2 border-l-2 border-line pl-3 text-sm leading-relaxed text-muted">
              “{c.quote.length > 400 ? c.quote.slice(0, 400) + "…" : c.quote}”
            </blockquote>
          </li>
        ))}
      </ol>
    </section>
  );
}
