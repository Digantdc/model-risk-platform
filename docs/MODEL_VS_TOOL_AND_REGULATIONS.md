# Model vs. Tool, and Model-Risk Regulation by Country

Companion to `regulations.md` (deeper per-jurisdiction detail) and `MRM_GUIDANCE.md` /
`MODEL_TIERING_POLICY.md` (this platform's tiering, already built on SR 26-2). This file adds: (1)
a reusable MODEL-vs-TOOL classification test with worked trading-platform examples, and (2) a
by-country regulation table refreshed to September 2026, correcting several `regulations.md`
**(verify)** items. Not legal advice; primary sources are linked in §5.

---

## 1. What counts as a "model"

### SR 11-7 (2011) — the foundational definition, now historical
> "The term *model* refers to a quantitative method, system, or approach that applies statistical,
> economic, financial, or mathematical theories, techniques, and assumptions to process input data
> into quantitative estimates. A model consists of three components: an information input
> component, which delivers assumptions and data to the model; a processing component, which
> transforms inputs into estimates; and a reporting component, which translates the estimates into
> useful business information. ... The definition of model also covers quantitative approaches
> whose inputs are partially or wholly qualitative or based on expert judgment, provided that the
> output is quantitative in nature."
— SR 11-7 / OCC 2011-12, Board of Governors of the Federal Reserve System, Apr 4 2011. **Note:**
the live SR 11-7 page now 404s on federalreserve.gov, consistent with it being superseded (below);
text reproduced from the well-corroborated original — check the Fed's archive if quoting formally.

Model risk, per the same letter: risk of adverse consequences from decisions based on incorrect or
misused model outputs — split evenly between *fundamental errors* and *misuse outside intended
purpose*. That second half is the part small platforms most often ignore.

### SR 26-2 (2026) — supersedes SR 11-7, already adopted in this platform's docs
Issued jointly by the Fed, OCC and FDIC, **17 Apr 2026**; supersedes **SR 11-7** and **SR 21-8**
(BSA/AML models, 2021). `MRM_GUIDANCE.md` already tracks this; consistent with it, the key
deltas from SR 11-7 are:
- **Narrower, "complex"-gated definition.** A model is now a "**complex** quantitative method...
  that applies statistical, economic, or financial theories to process input into quantitative
  estimates," and the letter explicitly **excludes "simple arithmetic calculations, such as those
  found within spreadsheets, as well as deterministic rule-based processes."** SR 11-7's
  input/processing/reporting architecture language is dropped.
- **Materiality replaces uniform treatment.** "Model purpose, together with model exposure,
  determines model materiality." Immaterial models need only identification + performance
  monitoring; high-materiality models get full rigor.
- **No prescribed validation cadence** — SR 11-7's implicit annual-review norm is gone; frequency
  is risk-based and left to the institution.
- **Generative and agentic AI are explicitly out of scope** — called "novel and rapidly evolving";
  agencies plan a separate RFI. Non-generative statistical/ML models remain fully in scope.
- **Scope**: "most relevant" to Fed-regulated banks with **>$30B** total assets (up from the FDIC's
  prior $1B marker), but can still reach smaller institutions with concentrated model reliance.
  Explicitly non-binding — "non-compliance ... will not result in supervisory criticism" — yet it
  is already the industry reference the way SR 11-7 was.
- Sources: [Fed SR 26-2](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm) ·
  [attachment PDF](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf) ·
  [Sullivan & Cromwell memo](https://www.sullcrom.com/insights/memo/2026/April/OCC-Fed-FDIC-Issue-Revised-Guidance-Model-Risk-Management) ·
  [Baker Tilly](https://www.bakertilly.com/insights/updated-interagency-guidance-on-model-risk-management)

**Practical read:** SR 26-2's own exclusion test ("simple arithmetic" / "deterministic rule-based"
= not a model) is now the cleanest primary-source statement of the model/tool line in US guidance,
and it matches what UK and Canadian supervisors already do by other names (DQM; risk-based tiering
below).

---

## 2. The MODEL-vs-TOOL decision test

Ask in order; stop at the first clear "no" chain, but materiality (Q8) can still pull a "tool" back
into lightweight governance.

1. **Theory, not just arithmetic** — does it apply a statistical/economic/financial/mathematical
   theory to transform inputs into an estimate, vs. a fixed formula on observable numbers? (SR 11-7
   def.; SR 26-2 "complex" gate)
2. **Estimation under uncertainty** — is the output an estimate of something not directly
   observable, vs. a deterministic computation of a defined, checkable quantity? (SR 26-2 excludes
   "deterministic rule-based processes"; SS1/23 DQM concept)
3. **Self-generated assumptions/judgment** — does the method choose or fit its own assumptions
   (fade curves, betas, thresholds), vs. consuming assumptions the user supplies transparently? (SR
   11-7 qualitative-input clause; SS1/23 "complex in nature")
4. **Simplification of reality needing conceptual challenge** — would an independent reviewer need
   to interrogate the *theory/method*, not just re-check the arithmetic, to trust the output? (SR
   11-7 validation — conceptual soundness / effective challenge)
5. **Drives a decision** — does the output materially affect a capital, trading, or risk decision
   (the "use test")? (SR 11-7 misuse-is-risk; SS1/23 DQM "material bearing on business decisions";
   OSFI E-23 materiality)
6. **Fitted/trained/tuned component** — are any parameters learned, calibrated, or optimized
   against historical data rather than derived analytically? (SR 26-2 complexity gate; OSFI E-23 and
   MAS AI-MRM explicit ML/AI coverage)
7. **Complexity** — multiple interacting steps, regime-dependence, or opacity, vs. one transparent,
   auditable step? (SR 26-2 "complex"; SS1/23 "complex in nature")
8. **Materiality override** — regardless of 1–7, is impact + complexity high enough to justify full
   independent validation, or does a lighter, documented-and-controlled tier suffice? (SS1/23 DQM
   regime; SR 26-2 materiality = exposure × purpose; OCC 2021-39 proportionality)

### Worked examples

| Component | Verdict | Why |
|---|---|---|
| ML classifier (e.g., P(target return) ranker) | **Model** | Fitted on data, estimates under uncertainty, drives decisions — yes to 1,2,3,5,6,7 |
| DCF with self-generated fade/terminal assumptions | **Model** | Forecasts unobservable future cash flows; the fade curve and terminal value are theory-driven judgment calls the engine makes, not user-supplied constants |
| Reverse-DCF (price → implied growth) | **Borderline**, leans model | Same theory scaffold as the forward DCF (fade shape, discount rate) even though it algebraically solves for one variable; classify by whether *the shape assumptions* are fixed/transparent (→ DQM-like) or internally chosen (→ model-like) |
| WACC calculator | **Tool / DQM** | Deterministic CAPM/weighted-average arithmetic on supplied or quoted inputs; if the beta or ERP feeding it is itself a fitted regression, *that step* is the model — the WACC combination is not |
| Financial ratio (ROIC−WACC, P/E, etc.) | **Tool** | Arithmetic on reported/observable data; SR 26-2's explicit "simple arithmetic" exclusion |
| Backtested screen with data-tuned thresholds | **Model** | Thresholds are fitted/optimized against history, not theory-derived — classic overfitting exposure; needs train/test discipline and out-of-sample validation like any fitted model, even though it "looks like" a rule engine |
| Option pricing (Black-Scholes) engine | **Borderline**, commonly treated as tool/DQM | Closed-form, deterministic given its inputs — no fitted parameters of its own; but if the volatility input comes from a fitted vol-surface, *that* surface-fitting step is the model and BSM is the transparent formula consuming it. Practitioners split on this; let materiality/complexity (Q8) decide, document the choice |
| Implied-vol rank/percentile | **Tool** | Deterministic rank/percentile of an observed series against its own history; no forecast of an unknown. Misuse risk if treated as a predictive probability rather than a descriptive statistic |
| Dealer-gamma estimate | **Model** | Infers an unobservable quantity (dealer positioning) from assumptions about open interest, moneyness and which side dealers hold — genuine estimation under uncertainty dressed as "just a calculation" |
| PSI (population stability index) | **Tool** | Deterministic statistic on two observed distributions; a monitoring metric *of* model risk (SR 11-7 outcomes analysis), not itself a model. Bucket-count choice is a minor design decision, not a materiality flip |
| Data pipeline (ETL) | **Tool** (data governance, not MRM) | No theory-driven estimation; governed by data-lineage/quality principles (BCBS 239) rather than MRM — unless it contains an imputation/interpolation step that statistically estimates missing values, which should be inventoried separately as model-like |
| Dashboard aggregation (roll-ups, weighted averages) | **Tool** | Deterministic reporting layer over other components' outputs; governed by BCBS 239 reporting-integrity principles. If a weighting scheme embeds a fitted allocation, that scheme is the model, the dashboard is just display |

### The "borderline / model-like tool" class, and how regulators actually handle it

Every regime that has looked closely ends up with a **third bucket** between model and ordinary
tool, for things that are deterministic but material and complex enough to carry real risk:

- **UK PRA SS1/23** names it explicitly: **Deterministic Quantitative Methods (DQMs)** — "decision
  rules or algorithms" not classified as models. Where a DQM is **material and complex**, firms
  "should consider whether to apply the relevant aspects of the MRM framework" and must in any case
  have "sound and clearly documented management controls" over it. Practitioner guidance (Mitratech)
  warns against cataloguing *every* non-model tool — focus on the material ones.
- **Canada OSFI E-23** has no separate DQM label; it reaches the same place through **risk-based
  tiering** — a deterministic method with non-negligible risk still enters the inventory and gets a
  proportionate (not full) review intensity.
- **US SR 26-2** achieves it definitionally (excluded from "model" entirely if simple/deterministic)
  *plus* a materiality tier for whatever remains in-scope — effectively three tiers: excluded tool →
  immaterial model (identify + monitor) → material model (full rigor).
- **Practical rule for a small platform:** give every DQM/model-like tool an owner, a one-paragraph
  method note, change control, and a periodic look — without the full independent-effective-
  challenge validation reserved for true models. That is what SS1/23 Principle 5 calls a
  "documented mitigant" and what SR 26-2 calls proportionate-to-materiality treatment.

---

## 3. Regulations by jurisdiction (Sep 2026 snapshot)

| Jurisdiction | Instrument | Issuer / date / effective | Scope | Model definition notes | Tools / DQM / AI treatment |
|---|---|---|---|---|---|
| **US** | **SR 26-2** (replaces SR 11-7, SR 21-8) | Fed/OCC/FDIC, 17 Apr 2026; no fixed compliance date | Banks, "most relevant" >$30B assets | "Complex" quantitative method; excludes simple arithmetic & deterministic rules | Explicit non-model carve-out; materiality-tiered; GenAI/agentic AI out of scope (RFI pending) |
| **UK** | **PRA SS1/23** | PRA, 2023; effective 17 May 2024 | Banks/building societies/investment firms **with internal-model (IRB/IMA/IMM) approval** | Firm-defined but must cover complex spreadsheets & AI/ML | Explicit **DQM** concept: material+complex DQMs get relevant MRM treatment; no confirmed extension beyond IM-approved firms found |
| **EU** | ECB Guide to Internal Models / TRIM; **EU AI Act** + **Digital Omnibus** | ECB (ongoing); AI Act reg. 2024/1689, in force 1 Aug 2024; Omnibus in force 27 Jul 2026 | Internal-model banks (ECB); AI Act economy-wide | Internal models = regulatory-capital models; AI Act: "AI system," risk-tiered | Omnibus **delayed** high-risk dates: Annex III (incl. credit scoring) now **2 Dec 2027** (was 2 Aug 2026); Annex I (embedded AI) now **2 Aug 2028**; Art.50 transparency unchanged at 2 Aug 2026; watermarking pushed to 2 Dec 2026 |
| **Canada** | **OSFI Guideline E-23** | OSFI, final **11 Sep 2025**; effective **1 May 2027** | All FRFIs (banks, insurers, trusts); federally regulated pension plans **excluded** from final scope | Broad — "all methodologies that process input data to generate results"; **AI/ML expressly included** | 5 lifecycle stages (design, review/approval, deployment, monitoring, decommission); review frequency/intensity proportional to inherent risk; no separate tool carve-out named |
| **Singapore** | MAS AI Model Risk Management info paper; **Guidelines on AI Risk Management** | MAS, info paper Dec 2024; AI-RM **consultation** 13 Nov 2025, closed 31 Jan 2026, final not yet issued | All FIs; proportionate to size/AI use | FEAT (2018) principles; AI-RM guidelines cover full AI lifecycle incl. GenAI/agents | Proposed 12-month transition post-issuance; non-binding supervisory expectations, not yet final as of Sep 2026 |
| **India** | RBI credit model-risk guidance | Aug 2024 credit-only **draft did not become final**; superseded by a broader **June 24 2026 draft** ("Regulatory Principles for Model Risk Management, 2026"), comments closed 24 Jul 2026, **still not final** | 11 categories of REs (banks, NBFCs, ARCs, CICs, co-op banks, AIFIs, etc.); all models incl. 3rd-party & AI/ML | Broadened from "credit models" to all models; to supersede Ch.3 of the 2002 Credit Risk Guidance Note | Board-approved policy; new models comply within 3 months of issuance, existing within 6 months (as drafted) |
| **Hong Kong** | HKMA Supervisory Policy Manual; GenAI circular | SPM (ongoing); GenAI customer-protection circular **19 Aug 2024**; Sandbox++ expanded **5 Mar 2026** | Banks; GenAI circular = customer-facing use | IRB validation modules; no separate "model" definition surfaced | GenAI circular requires opt-out/human intervention + continuous output monitoring; Sandbox++ now spans banking, securities, insurance, MPF |
| **Japan** | FSA Principles for Model Risk Management; AI Discussion Paper | Principles Nov 2021; AI Discussion Paper **v1.0 Mar 2025**, **v1.1 Mar 2026** | Initially largest internationally active banks | 8 principles: governance, inventory, development, validation, monitoring, vendor-model mitigation, audit | AI paper links AI risk to existing MRM principles via 3-lines-of-defense; emphasizes accountability, verifiability, fairness |
| **Australia** | APRA CPS 230 (operational risk); CPG 235 (data) | CPS 230 effective **1 Jul 2025** | ADIs/insurers; no standalone model-risk standard | No APRA model definition; model risk sits inside operational-risk framework | Model resilience/3rd-party dependency in scope only where it supports a "critical operation" |
| **Switzerland** | **FINMA Guidance 08/2024** | FINMA, **18 Dec 2024** | Supervised financial institutions | No standalone model definition; guidance targets AI-driven operational/model risk (robustness, correctness, explainability, bias) | Requires centralized AI inventory, governance, and monitoring of AI use cases — confirmed guidance number, correcting prior "(verify)" |
| **Basel / international** | BCBS digitalisation-of-finance report; BCBS 516 (Operational Resilience); BIS FSI explainability paper | BCBS 2024 report; ongoing | G-SIBs/D-SIBs directly; de facto standard elsewhere | No new "model" definition | BCBS 516 treats AI as critical infrastructure requiring stress-testing/governance; BIS FSI paper addresses AI explainability for supervisors; no single BCBS "AI model risk" standard exists yet |

---

## 4. Model inventory — frequency attributes

Neither OSFI E-23 nor PRA SS1/23 publishes a rigid field-by-field inventory schema (both leave
field design to the firm) — but both anchor the same principle, which is the citable standard:

> Review **frequency and intensity** should be **driven by the model's inherent risk** — OSFI
> E-23 (2025), lifecycle "monitoring" stage; reinforced by its requirement to document retraining
> events and define drift/performance thresholds that trigger re-validation or suspension.

For an inventory schema, track **four distinct frequencies per model/tool** (they are not the same
clock and commonly drift apart):
1. **Run/scoring frequency** — how often the component actually produces output (real-time, daily,
   on-demand).
2. **Retrain/recalibration frequency** — how often fitted parameters are re-estimated (SR 26-2 and
   OSFI E-23 both expect this logged as a discrete, approved event, not silent).
3. **Revalidation/review frequency** — how often independent challenge repeats; risk-based per SR
   26-2 and SS1/23 Principle 4, not a fixed annual default under either.
4. **Data refresh frequency** — how often the underlying input data is refreshed/re-pulled,
   distinct from retraining (a model can run daily on stale weekly-refreshed data).

Source: [OSFI Guideline E-23 overview — Torys](https://www.torys.com/our-latest-thinking/publications/2025/10/osfi-updates-and-expands-scope-of-guideline-e-23);
[Blakes summary](https://www.blakes.com/insights/osfi-releases-final-guideline-e-23-for-model-risk-management-and-ai-use-by-frfis/).
Treat any vendor blog's "Appendix 1 field list" as secondary — the primary OSFI PDF is the
authority if you need the literal field names.

---

## 5. Sources

**SR 26-2 / US:** [Fed SR2602.htm](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm) ·
[attachment](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf) ·
[Sullivan & Cromwell](https://www.sullcrom.com/insights/memo/2026/April/OCC-Fed-FDIC-Issue-Revised-Guidance-Model-Risk-Management) ·
[Baker Tilly](https://www.bakertilly.com/insights/updated-interagency-guidance-on-model-risk-management) ·
[Domino.ai](https://domino.ai/data-science-dictionary/sr-26-2) · [ValidMind](https://validmind.com/blog/sr-26-2-what-every-bank-needs-to-know-and-why-acting-now-is-a-competitive-advantage/) ·
[KPMG, "From compliance to value"](https://kpmg.com/us/en/articles/2026/compliance-value-navigating-transformation.html)

**Model-vs-tool practitioner sources:** [KPMG, "How AI is changing model risk management" (2026)](https://kpmg.com/us/en/articles/2026/ai-model-risk.html) ·
[Mitratech, "What are DQMs"](https://mitratech.com/resource-hub/blog/what-are-dqms-and-why-are-we-talking-about-them/) ·
[Deloitte Canada, MRM](https://www2.deloitte.com/ca/en/pages/risk/articles/model-risk-management-2.html) ·
[CIMCON, EUC risks](https://cimcon.com/use-cases/end-user-computing-risks-what-is-an-euc-what-are-the-risks/) ·
[Apparity, EUC governance](https://apparity.com/euc-solutions/euc-governance/what-is-an-euc-why-are-there-risks/)

**UK:** [PRA SS1/23](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/may/model-risk-management-principles-for-banks-ss) ·
[Mitratech DQM explainer](https://mitratech.com/resource-hub/blog/what-are-dqms-and-why-are-we-talking-about-them/)

**EU:** [Gibson Dunn, Omnibus deadlines](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/) ·
[ComplianceHub.Wiki](https://compliancehub.wiki/eu-digital-omnibus-ai-act-deadline-deferral-annex-iii-2027/)

**Canada:** [OSFI E-23 — Torys](https://www.torys.com/our-latest-thinking/publications/2025/10/osfi-updates-and-expands-scope-of-guideline-e-23) ·
[Blakes](https://www.blakes.com/insights/osfi-releases-final-guideline-e-23-for-model-risk-management-and-ai-use-by-frfis/)

**Singapore:** [MAS AI-RM consultation](https://www.mas.gov.sg/publications/consultations/2025/consultation-paper-on-guidelines-on-artificial-intelligence-risk-management) ·
[MAS media release](https://www.mas.gov.sg/news/media-releases/2025/mas-guidelines-for-artificial-intelligence-risk-management)

**India:** [RBI 2026 draft — Lexology](https://www.lexology.com/library/detail.aspx?g=3ca3573e-7f9b-4ba3-9aff-97c7073b20bf) ·
[Vinod Kothari Consultants](https://vinodkothari.com/2026/06/rbi-draft-model-risk-management-guidelines-2026/) ·
[CorpLawUpdates](https://www.corplawupdates.in/updates/rbi-draft-guidance-model-risk-management-2026-ai-ml-banks-nbfcs)

**Hong Kong:** [HKMA GenAI Sandbox++](https://www.hkma.gov.hk/eng/news-and-media/press-releases/2026/03/20260305-3/) ·
[Freshfields](https://www.freshfields.com/en/our-thinking/blogs/risk-and-compliance/hong-kong-financial-regulators-issue-rules-on-the-use-of-ai-102jrmt)

**Japan:** [FSA AI Discussion Paper v1.1](https://www.fsa.go.jp/en/news/2026/20260303/aidp.html) · [v1.0 summary](https://www.fsa.go.jp/en/news/2025/20250304/aidp_summary_en.pdf)

**Switzerland:** [FINMA Guidance 08/2024](https://www.finma.ch/en/news/2024/12/20241218-mm-finma-am-08-24/)

**Basel/international:** [FSB, AI adoption monitoring](https://www.fsb.org/uploads/P101025.pdf) ·
[BIS FSI, AI explainability](https://www.bis.org/fsi/fsipapers24.pdf)

**Colorado AI Act (US state, referenced in `regulations.md`):** repealed/replaced by SB 26-189
(signed 14 May 2026), now effective **1 Jan 2027** — corrects the prior "(verify current effective
date)" flag. [Akin](https://www.akingump.com/en/insights/ai-law-and-regulation-tracker/colorado-postpones-implementation-of-colorado-ai-act-sb-24-205) ·
[McDermott](https://www.mcdermottlaw.com/insights/colorado-ai-law-in-flux-comprehensive-replacement-bill-signed-after-federal-court-blocks-predecessors-enforcement/)
