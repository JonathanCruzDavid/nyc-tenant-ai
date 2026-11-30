import type { Metadata } from "next";
import Link from "next/link";
import { DATA_SOURCES, NOT_COVERED } from "@/lib/sources";

export const metadata: Metadata = { title: "Sources & how it works | NYC Tenant AI" };

export default function About() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-5 py-12 leading-relaxed">
      <Link href="/" className="text-sm text-accent hover:underline">← Back to questions</Link>
      <h1 className="text-3xl font-semibold tracking-tight">Sources & how it works</h1>

      <section className="flex flex-col gap-3">
        <h2 className="text-xl font-semibold">Where the law text comes from</h2>
        <p className="text-muted">
          Answers are generated only from the statute text below. Every claim in an answer links to the section it
          came from, with the exact quoted wording, so you can check it yourself.
        </p>
        <ul className="flex flex-col gap-4">
          {DATA_SOURCES.map((s) => (
            <li key={s.name} className="rounded-lg border border-line bg-surface p-4">
              <p className="font-medium">{s.name}</p>
              <p className="text-sm text-muted">
                Source: <a href={s.url} target="_blank" rel="noreferrer" className="text-accent hover:underline">{s.publisher}</a>
                {" · "}{s.asOf}
              </p>
              <p className="mt-2 text-sm">{s.covers}</p>
            </li>
          ))}
        </ul>
        <p className="text-sm text-muted">
          Statutes are public law. The text shown here was copied from the source above and may differ in
          formatting from the official versions. Always confirm with the official text.
        </p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-xl font-semibold">What it does not cover</h2>
        <ul className="list-disc pl-5 text-muted">
          {NOT_COVERED.map((item) => <li key={item}>{item}</li>)}
        </ul>
        <p className="text-sm text-muted">
          When a question falls outside these laws, the assistant is instructed to say so rather than guess.
        </p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-xl font-semibold">How an answer is made</h2>
        <ol className="list-decimal pl-5 text-muted">
          <li>Your question is rewritten into a few searches using legal terms (Claude Haiku).</li>
          <li>Keyword and meaning-based search find the most relevant statute sections.</li>
          <li>Claude Opus writes an answer using only those sections, and the citations come from the sections themselves.</li>
        </ol>
        <p className="text-sm text-muted">
          In testing on 40 questions about these laws with known answers, about 9 in 10 answers contained every
          expected fact. That means about 1 in 10 answers is incomplete. Treat every answer as a starting point.{" "}
          <a href="https://github.com/JonathanCruzDavid/nyc-tenant-ai" className="text-accent hover:underline">
            Full evaluation results
          </a>
        </p>
      </section>

      <p className="text-sm">
        Read the <Link href="/terms" className="text-accent hover:underline">Terms of Use & Disclaimer</Link>.
      </p>
    </main>
  );
}
