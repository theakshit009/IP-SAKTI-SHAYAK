function Landing({ onLaunchAssistant }) {
  return (
    <div>
      <header className="max-w-[80vw] mx-auto px-8 grid grid-cols-1 md:grid-cols-[1.05fr_0.95fr] gap-16 pt-5 pb-20 items-start">
        <div>
          <h1 className="font-display font-bold text-[4vw] leading-[1.16] text-[#F5EFDE] max-w-[15ch]">
            Ask a question about Ayurvedic IP. Trace every answer back to the law.
          </h1>
          <p className="mt-6 text-[16.5px] text-inklight max-w-[46ch]">
            IP-SAKTI Sahayak retrieves from the Patents Act, the Biological Diversity Act,
            and TKDL prior-art records — then shows you exactly which section backs each
            claim, in plain language.
          </p>
          <div className="mt-7 flex flex-wrap gap-4 items-center">
            <button
              type="button"
              onClick={onLaunchAssistant}
              className="bg-turmeric text-[#1A1410] font-semibold text-[14.5px] px-6 py-3.5 rounded-sm hover:bg-turmericbright transition-colors cursor-pointer"
            >
              Ask a question
            </button>
            <a
              href="#how"
              className="text-parchment text-[14.5px] border-b border-inkfaint pb-0.5 hover:border-parchment transition-colors"
            >
              See how it works
            </a>
            <a
              href="#scope"
              className="text-inklight text-[14.5px] border-b border-inkfaint/60 pb-0.5 hover:text-parchment hover:border-parchment transition-colors"
            >
              What&apos;s in scope
            </a>
          </div>
          <p className="mt-6 text-[12.5px] text-inkfaint max-w-[42ch]">
            Informational guidance only. Not a substitute for advice from a qualified
            IP professional.
          </p>
        </div>

        <div className="relative bg-parchment text-ink rounded-sm px-7 pt-6 pb-5 shadow-[0_24px_60px_-20px_rgba(0,0,0,0.55)]">
          <div className="absolute top-0 left-0 right-0 h-1 rounded-t-sm bg-gradient-to-r from-turmeric via-seal to-herb" />
          <div className="text-lg text-inkfaint mb-3.5">A real query, answered by the system</div>
          <div className="font-display italic text-xl text-ink pb-4 mb-4 border-b border-ink/10">
            &ldquo;I&apos;ve modified a classical Ashwagandha formula — can I patent it?&rdquo;
          </div>
          <div className="text-sm text-[#2A2E22] leading-relaxed">
            Claims relating to extracts or isolated active ingredients from Ashwagandha
            are generally not novel, since <em className="font-display italic">Withania somnifera</em>&apos;s therapeutic use
            is already documented traditional knowledge{' '}
            <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11.5px] font-semibold px-2 py-0.5 rounded animate-chip-highlight [animation-delay:150ms] motion-reduce:animate-none">
              Patents Act &middot; Sec. 3(p)
            </span>
            . The formulation is recorded as prior art under{' '}
            <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11.5px] font-semibold px-2 py-0.5 rounded animate-chip-highlight [animation-delay:450ms] motion-reduce:animate-none">
              TKDL &middot; AK/3829
            </span>{' '}
            as Ashwagandhadi Churna, drawn from{' '}
            <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11.5px] font-semibold px-2 py-0.5 rounded animate-chip-highlight [animation-delay:750ms] motion-reduce:animate-none">
              Charaka Samhita
            </span>
            .
          </div>
          <div className="mt-5 pt-3.5 border-t border-ink/10 flex justify-between text-[11.5px] text-inkfaint">
            <span>Retrieved &amp; verified against 273 indexed provisions</span>
            <span>Section 3(p) &middot; Charaka Samhita</span>
          </div>
        </div>
      </header>

      <section className="border-t border-parchment/[0.14] py-18">
        <div className="max-w-[1180px] mx-auto px-8">
          <div className="max-w-[56ch] mb-11">
            <h2 className="font-display font-medium text-[28px] leading-tight text-[#F5EFDE]">
              A confident answer isn&apos;t the same as a correct one.
            </h2>
            <p className="mt-3.5 text-[15px] text-inklight">
              A general-purpose chatbot can sound just as fluent whether it&apos;s right or
              wrong. Early in this project, our own system cited an outdated provision
              of the Biological Diversity Act — and because that answer was traceable,
              we could find exactly which document was stale, and fix it.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-7">
            <div className="rounded-sm p-6 text-[13.5px] leading-relaxed bg-seal/[0.08] border border-seal/30 text-inklight">
              <div className="text-[12px] font-semibold mb-3 text-[#CC9999]">A general-purpose chatbot</div>
              Yes, under the Biological Diversity Act, approval is required before
              commercialising an invention based on an Indian biological resource.
              The requirement depends on who you are and what you&apos;re doing.
              <br /><br />
              <span className="text-[#CC9999]">&mdash; no source given, no way to verify this is current law</span>
            </div>
            <div className="rounded-sm p-6 text-[13.5px] leading-relaxed bg-herb/[0.08] border border-herb/35 text-parchment">
              <div className="text-[12px] font-semibold mb-3 text-parchment">IP-SAKTI Sahayak</div>
              Persons covered under{' '}
              <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11px] font-semibold px-2 py-0.5 rounded">
                Sec. 3(2)
              </span>{' '}
              must obtain prior NBA approval before grant. Persons covered under{' '}
              <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11px] font-semibold px-2 py-0.5 rounded">
                Sec. 7
              </span>{' '}
              must register before grant, and seek approval only at commercialisation{' '}
              <span className="inline-block bg-herb/10 text-herb border border-herb/40 text-[11px] font-semibold px-2 py-0.5 rounded">
                Sec. 6(1A)/(1B)
              </span>
              .
              <br /><br />
              <span className="text-herbbright">&mdash; every clause traced to a specific, checkable provision</span>
            </div>
          </div>

          <p className="mt-7 font-display italic text-[13.5px] text-inklight max-w-[62ch]">
            The point isn&apos;t that our model is smarter. It&apos;s that when it&apos;s wrong, you
            — or we — can find out exactly why.
          </p>
        </div>
      </section>

      <section id="how" className="border-t border-parchment/[0.14] py-18">
        <div className="max-w-[1180px] mx-auto px-8">
          <div className="max-w-[56ch] mb-11">
            <h2 className="font-display font-medium text-[28px] leading-tight text-[#F5EFDE]">
              How an answer gets built
            </h2>
            <p className="mt-3.5 text-[15px] text-inklight">
              Four steps, each one designed to be checked rather than trusted blindly.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 border-t border-parchment/[0.14]">
            <div className="pt-7 px-6 md:border-r border-parchment/[0.14] pb-6 md:pb-0">
              <div className="font-display text-[13px] text-turmericbright mb-3.5">01</div>
              <h3 className="font-display text-[17px] text-[#F5EFDE] mb-2">Classify</h3>
              <p className="text-[13.5px] text-inklight">
                A short set of questions places your formulation into one of five
                categories — classical, proprietary, new drug, phytopharmaceutical,
                or food/cosmetic — since each carries different IP treatment.
              </p>
            </div>
            <div className="pt-7 px-6 md:border-r border-parchment/[0.14] pb-6 md:pb-0">
              <div className="font-display text-[13px] text-turmericbright mb-3.5">02</div>
              <h3 className="font-display text-[17px] text-[#F5EFDE] mb-2">Retrieve</h3>
              <p className="text-[13.5px] text-inklight">
                The system searches a curated, section-indexed corpus of statutes,
                guidelines, and TKDL records for the passages most relevant to your
                question and formulation category.
              </p>
            </div>
            <div className="pt-7 px-6 md:border-r border-parchment/[0.14] pb-6 md:pb-0">
              <div className="font-display text-[13px] text-turmericbright mb-3.5">03</div>
              <h3 className="font-display text-[17px] text-[#F5EFDE] mb-2">Answer</h3>
              <p className="text-[13.5px] text-inklight">
                A response is generated using only what was retrieved — never
                general knowledge, never an invented citation.
              </p>
            </div>
            <div className="pt-7 px-6">
              <div className="font-display text-[13px] text-turmericbright mb-3.5">04</div>
              <h3 className="font-display text-[17px] text-[#F5EFDE] mb-2">Verify</h3>
              <p className="text-[13.5px] text-inklight">
                Every citation is checked against the retrieved source before you
                see it. If nothing reliable is found, the system says so instead of
                guessing.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="scope" className="border-t border-parchment/[0.14] py-18">
        <div className="max-w-[1180px] mx-auto px-8">
          <div className="max-w-[56ch] mb-11">
            <h2 className="font-display font-medium text-[28px] leading-tight text-[#F5EFDE]">
              Built for India, for now.
            </h2>
            <p className="mt-3.5 text-[15px] text-inklight">
              An honest boundary is more useful than an overstated one.
            </p>
          </div>

          <div className="bg-parchment/[0.04] border border-parchment/[0.14] rounded-sm p-8 grid grid-cols-1 md:grid-cols-2 gap-8">
            <div>
              <h3 className="text-[15px] font-semibold text-parchment mb-3.5">In this version</h3>
              <ul className="text-[13.5px] text-inklight space-y-2 pl-4 marker:text-herbbright list-disc">
                <li>Patents Act, 1970 (as amended, 2024 Rules)</li>
                <li>Biological Diversity Act, 2002 (as amended 2023, 2024 Rules)</li>
                <li>CGPDTM Traditional Knowledge &amp; Biological Material Guidelines</li>
                <li>TKDL sample prior-art records</li>
                <li>Five-way formulation classification</li>
              </ul>
            </div>
            <div>
              <h3 className="text-[15px] font-semibold text-parchment mb-3.5">Planned, not yet built</h3>
              <ul className="text-[13.5px] text-inklight space-y-2 pl-4 marker:text-turmericbright list-disc">
                <li>International regimes — TRIPS, Nagoya, WIPO GRATK, PCT, Madrid</li>
                <li>Trade Marks Act coverage for brand/proprietary protection</li>
                <li>Multilingual delivery via Bhashini</li>
                <li>Knowledge-graph &amp; multi-step agentic reasoning</li>
              </ul>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}

export default Landing
