import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Terms of Use & Disclaimer | NYC Tenant AI" };

const UPDATED = "November 30, 2026";

export default function Terms() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-5 py-12 leading-relaxed">
      <Link href="/" className="text-sm text-accent hover:underline">← Back to questions</Link>
      <h1 className="text-3xl font-semibold tracking-tight">Terms of Use & Disclaimer</h1>
      <p className="text-sm text-muted">Last updated {UPDATED}</p>

      <Section title="Legal information, not legal advice">
        NYC Tenant AI is a free educational demonstration. It provides general information about selected New York
        State and New York City laws. It does not provide legal advice, and nothing on this site is a substitute for
        advice from a licensed attorney about your specific situation. Using this site does not create an
        attorney-client relationship with anyone.
      </Section>

      <Section title="Answers may be wrong, incomplete, or out of date">
        Answers are generated automatically by an artificial intelligence system and can contain errors, omit
        important exceptions, or misread the law. The site covers only some laws (see{" "}
        <Link href="/about" className="text-accent hover:underline">Sources & how it works</Link>). It does not include court
        decisions or regulations, which often change how a statute applies. The law changes, and the text here may not
        reflect the most recent amendments. Always check the official text of the law and, before you act, speak with a
        tenant attorney, a legal services organization, or call 311.
      </Section>

      <Section title="No warranty">
        The site and all answers are provided “as is” and “as available,” without warranties of any kind, express or
        implied, including accuracy, completeness, timeliness, fitness for a particular purpose, and non-infringement.
      </Section>

      <Section title="Limitation of liability">
        To the fullest extent permitted by law, the developer of this site is not liable for any loss or damage of any
        kind arising from your use of, or reliance on, the site or any answer it provides, including decisions you make
        about your housing, rent, deposits, or any legal proceeding. You use the site at your own risk and are
        responsible for verifying any information before relying on it.
      </Section>

      <Section title="Privacy">
        Don&apos;t include names, addresses, or other personal details in your questions. Your question is sent to
        Anthropic (the provider of the Claude AI models) to generate the answer, and is handled under Anthropic&apos;s
        terms. This site does not save your questions to a database or log them. So repeated questions can be answered
        quickly, an answer may be kept in the server&apos;s temporary memory for up to 24 hours, filed under a one-way
        code made from the question rather than the question itself. The site uses Cloudflare Turnstile to block
        automated traffic, which is subject to Cloudflare&apos;s privacy policy. Like most websites, its hosting
        providers may keep standard technical logs (such as IP addresses) for security and rate limiting. To
        trace abuse, the site records each request&apos;s time, outcome and cost with a scrambled visitor code made
        from the IP address. The code can&apos;t be turned back into the address, changes every day, and is
        deleted after 30 days. The question itself is not recorded.
      </Section>

      <Section title="Fair use of the service">
        To keep the demo available, questions are limited per visitor per hour, the site has an overall hourly and
        daily usage cap, and questions unrelated to renting are declined. Don&apos;t attempt to overload, scrape,
        automate, or misuse the service, or use it for purposes other than asking about renters&apos; rights.
      </Section>

      <Section title="Changes">
        These terms may be updated at any time. Continuing to use the site after an update means you accept the
        updated terms. Questions or corrections:{" "}
        <a href="https://github.com/JonathanCruzDavid/nyc-tenant-ai/issues" className="text-accent hover:underline">
          open an issue on GitHub
        </a>.
      </Section>
    </main>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-muted">{children}</p>
    </section>
  );
}
