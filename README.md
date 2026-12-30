<!-- showcase:banner:start -->
<p align="center">
  <img src="docs/images/banner.png" alt="agentic-customer-success-skill by CompleteTech LLC" width="100%">
</p>
<!-- showcase:banner:end -->

<!-- showcase:nav:start -->
**CompleteTech LLC Skills** · [Start here](ONBOARDING.md) · [Agent instructions](SKILL.md) · [Skill library](https://github.com/CompleteTech-Skills/agentic-services-orchestrator-skill/blob/main/references/skill-family.md) · [Contributing](CONTRIBUTING.md)
<!-- showcase:nav:end -->

<div align="center">

# Agentic Customer Success Skill

<!-- showcase:badges:start -->
![Language Python](https://img.shields.io/badge/language-Python-1E3A8A)
![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20%7C%20Codex-005ADD)
![License MIT](https://img.shields.io/badge/license-MIT-64748B)
<!-- showcase:badges:end -->

<!-- showcase:tagline:start -->
<!-- showcase:tagline:generated sha256=0ceade9d1b4b774d87951e420241197b4986cdd5ba5993c8fac378c3a67bc1cb -->
**Create branded CompleteTech LLC customer success PDFs (account profiles, health scorecards, QBRs, renewal and expansion briefs).**
<!-- showcase:tagline:end -->

</div>

---

A CompleteTech LLC agent skill for creating customer success and account management artifacts for agentic development clients.

## About

Part of the CompleteTech LLC agentic services skill library. This skill keeps post-contact and post-sale client relationships organized through verified routing, follow-up, health, renewal, expansion, and advocacy artifacts.

## OpenClaw / ClawHub Metadata

- Skill key: `agentic-customer-success-skill`
- Version: `1.0.2` (in `SKILL.md`)
- Homepage: https://github.com/CompleteTech-Skills/agentic-customer-success-skill
- README: https://github.com/CompleteTech-Skills/agentic-customer-success-skill#readme
- Runtime binaries: `python3`
- Python packages: `reportlab==4.5.1`, `pyyaml==6.0.3` (optional PNG preview: `pypdfium2==5.8.0`, `pillow==13.0.0`)
- Intended registry/discovery tags: `latest`, `completetech`, `codex-skill`, `agentic-development`, `agentic-workflows`, `customer-success`, `account-management`, `renewal`, `pdf`, `pdf-generator`
- License: repository code, templates, and documentation use MIT; the repository is prepared for ClawHub publishing, not yet published (see `CLAW_HUB_PUBLISHING.md`).
- Brand assets: CompleteTech LLC names, logos, seals, and brand assets are reserved; see `BRAND_ASSETS.md`.

## Workflow Diagram

Source: [assets/diagrams/workflow.mmd](assets/diagrams/workflow.mmd).


```mermaid
flowchart LR
  A[Verified account facts] --> B[Contact routing]
  B --> C[Follow-ups and commitments]
  C --> D{Account signal}
  D -->|Healthy| E[Renewal or expansion plan]
  D -->|Risk| F[Recovery or escalation plan]
  E --> G[Advocacy timing]
  F --> C
  classDef source fill:#eef6ff,stroke:#3778c2,color:#102a43;
  classDef gate fill:#fff7e6,stroke:#c97a12,color:#3d2600;
  classDef output fill:#eefaf0,stroke:#2f8f46,color:#12351d;
  class A,B,C source;
  class D gate;
  class E,F,G output;
```

## What It Does

- Selects the right customer success artifact by customer situation, account stage, relationship risk, contact-routing need, support issue, renewal timing, or expansion opportunity.
- Drafts account profiles, contact maps, routing guides, meeting notes, follow-up trackers, health scorecards, relationship risk logs, renewal reviews, expansion briefs, QBRs, support escalation summaries, satisfaction surveys, referral/testimonial request plans, executive check-ins, at-risk recovery plans, offboarding checklists, stakeholder change notes, cadence plans, success criteria reviews, and adoption check-ins.
- Keeps customer management focused on verified facts, clear ownership, practical next steps, and appropriate human review.
- Helps agents avoid missed follow-ups, wrong-contact messages, invented sentiment, unsupported renewal assumptions, and premature testimonial/referral requests.

## Contents

- `SKILL.md` - operating instructions, artifact-selection guide, and activation metadata.
- `references/customer-success-catalog.md` - reusable customer success artifact templates.
- `references/use-case-decision-table.md` - quick guide for choosing the right artifact.
- `references/customer-success-lifecycle.md` - flow from first contact through delivery, launch, renewal, expansion, or offboarding.
- `references/customer-success-positioning.md` - CompleteTech LLC language, contact routing, and guardrails.
- `references/template-index.json` - machine-readable metadata for the 20 artifact templates.
- `scripts/render_customer_success.py` - deterministic artifact listing and rendering helper.
- `scripts/render_pdf.py` - branded CompleteTech PDF generator (Markdown -> PDF + optional PNG preview).
- `scripts/validate_package.py` - read-only checkout check; it runs no generator.
- `scripts/validate_quality.py` - the full quality checks (see `QUALITY.md`); `.github/workflows/quality.yml` runs it on push and pull request.
- `tests/test_package_contract.py` - unit tests for the package checks.
- `requirements.txt` - pinned Python dependencies for branded PDF rendering and optional PNG previews.
- `assets/examples/` - example Markdown, PDF, PNG, and DOCX files.
- `assets/diagrams/workflow.mmd` - workflow diagram source.
- `assets/logo.png` and `assets/logo-dark.png` - CompleteTech LLC logos used in documents and repository materials.
- `agents/openai.yaml` - Codex display name, short description, default prompt, and explicit-invocation policy (`allow_implicit_invocation: false`).
- [`agents/README.md`](agents/README.md) - Codex invocation policy, explicit activation with `$agentic-customer-success-skill`, and guidance for other harnesses.
- `ONBOARDING.md`, `QUALITY.md`, `CLAW_HUB_PUBLISHING.md`, `BRANDING.md`, `BRAND_ASSETS.md`, and `CONTRIBUTING.md` - setup, quality checks, ClawHub publishing, branding, brand assets, and contribution guidance.

## Quick Start

Use Python 3.12, the CI baseline. Install the pinned packages, list the templates, and render one:

```bash
python3 -m pip install -r requirements.txt
python3 scripts/render_customer_success.py --list
python3 scripts/render_customer_success.py \
  --template client-account-profile \
  --var client_name=Acme \
  --var workflow="support triage agent"
```

The renderer prints the filled Markdown. Unless you pass `--no-pdf`, it also writes a branded PDF to `output/client-account-profile.pdf`. Without reportlab it prints `[skip PDF]` and still exits with status 0. Placeholders you do not fill stay in braces, such as `{prepared_by}`.

Rendered artifacts are drafts. Replace placeholders with verified account, contact, communication, delivery, support, renewal, and approval facts before use.

To check the checkout without running a generator:

```bash
python3 scripts/validate_package.py
python3 -m unittest discover -s tests -p test_package_contract.py -v
```

## Example

Preview: [Client Health Scorecard & QBR Summary](assets/examples/example.png) (PNG, about 500 KB).

Example files: [Markdown](assets/examples/example.md) · [PDF](assets/examples/example.pdf) · [DOCX](assets/examples/example.docx).

**Internal account artifact: Northwind Trading Co. health scorecard & QBR**

- Health scorecard across engagement, product fit, adoption, commercial, and risk.
- Verified contact routing (sponsor, legal, billing), with the security contact awaiting confirmation.
- Open commitments, follow-ups, and an expansion signal for a returns workflow.
- Internal artifact only — not public proof.

To render a new draft of the same template in one command (branded PDF, Markdown, and PNG preview):

```bash
pip install -r requirements.txt
python3 scripts/render_customer_success.py --template client-health-scorecard \
  --out output/client-health-scorecard.pdf --png output/client-health-scorecard.png \
  --markdown-out output/client-health-scorecard.md \
  --logo assets/logo.png --title "Client Health Scorecard & QBR Summary" --doc-type "CUSTOMER SUCCESS — INTERNAL" \
  --subtitle "Account: <b>Northwind Trading Co.</b>" --meta "DOCUMENT NO.=CS-2026-0051" --meta "DATE=2026-06-10"
```

This writes new files and leaves the committed ones unchanged. The command passes no `--var` values, so the draft keeps placeholders such as `{client_name}`.

The committed `example.{md,pdf,png}` use curated, realistic demonstration data for the Northwind Trading Co. support-triage pilot; pass `--var key=value` to fill template placeholders with your own facts.

## Brand Notes

Use a practical, direct, professional tone. Customer success artifacts should help CompleteTech LLC keep client relationships organized: know the contacts, route messages correctly, track commitments, surface risks early, confirm success criteria, and ask for referrals or testimonials only with verified approval. Do not invent client facts, customer sentiment, approvals, renewal intent, testimonials, referrals, email addresses, or business outcomes.

## Runtime Permissions

This skill needs local filesystem access only for the documented renderer workflow. It reads bundled templates, references, examples, `assets/logo.png`, and user-provided Markdown or variables, then writes only to the selected `--out`, `--png`, `--markdown-out`, or default `output/` artifact paths. It runs local Python renderer entry points and does not require network access, credential access, persistence, privilege escalation, or destructive file operations.

## Network Boundary

This skill is local-only. It does not include outbound network helpers, callbacks, or any helper that posts customer-success run metadata to an external service. Installing the pinned packages with pip uses the network; rendering does not.

## License

Code, templates, and documentation are licensed under the MIT License. CompleteTech LLC names, logos, seals, and brand assets are reserved and are not licensed for reuse except to identify this project. See `LICENSE` and `BRAND_ASSETS.md`.

<!-- showcase:credit:start -->
<!-- generated-by: github-showcase-skill v=1.0.0 std=ct-std-v1 -->
<p align="center"><sub>README styled with <a href="https://github.com/CompleteTech-Skills/github-showcase-skill">github-showcase-skill</a> by CompleteTech LLC · <a href="https://github.com/CompleteTech-Skills/github-showcase-skill#quick-start">Get the skill</a></sub></p>
<!-- showcase:credit:end -->

<!-- showcase:footer:start -->
<p align="center">
  <a href="https://www.complete.tech">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo-dark.png">
      <img src="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo.png" alt="CompleteTech LLC" width="200">
    </picture>
  </a>
  <br>
  Built by <a href="https://www.complete.tech">CompleteTech LLC</a> · Innovation at Every Integration
</p>
<!-- showcase:footer:end -->
