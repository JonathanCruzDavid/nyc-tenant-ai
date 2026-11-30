import Ask from "./ask";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-10 px-5 py-12 sm:py-16">
      <header className="flex flex-col gap-3">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">NYC Tenant AI</h1>
        <p className="max-w-2xl text-base leading-relaxed text-muted">
          Ask about your rights as a New York City renter. Answers come only from the text of
          New York State and New York City law, and every claim links to the section it came from.
        </p>
        <p className="text-xs text-muted">
          Covers security deposits, Good Cause Eviction, lease renewals, heat and repairs, rent
          stabilization, broker fees, lockouts and more. Legal information, not legal advice.
        </p>
      </header>

      <Ask />

      <footer className="mt-auto border-t border-line pt-6 text-xs text-muted">
        Built with retrieval over 88 statute sections and Claude.{" "}
        <a href="https://github.com/JonathanCruzDavid/nyc-tenant-ai" className="underline hover:text-accent">
          Source code and evaluation results
        </a>
        .
      </footer>
    </main>
  );
}
