# Agent Metadata and Invocation Policy

This directory holds optional, harness-specific metadata for `agentic-customer-success-skill`. The canonical skill instructions live in [../SKILL.md](../SKILL.md).

## Codex Metadata (`agents/openai.yaml`)

[`openai.yaml`](openai.yaml) provides Codex UI metadata and an invocation policy:

- `interface.display_name`, `interface.short_description`, and `interface.default_prompt` supply the display text and starter prompt for Codex.
- `interface.default_prompt` references the existing skill key: `$agentic-customer-success-skill`.
- `policy.allow_implicit_invocation: false` is a deliberate Codex-specific setting. It disables implicit (automatic) skill activation in Codex so the skill runs only when invoked explicitly.

Because customer success artifacts handle account status, contact routing, renewal posture, support escalations, and approval gates, explicit invocation avoids accidentally drafting or routing client relationship documents during unrelated requests.

The `allow_implicit_invocation: false` setting, `default_prompt`, skill key (`agentic-customer-success-skill`), and YAML schema in `openai.yaml` are intentionally preserved.

## Explicit Invocation in Codex

Invoke the skill explicitly using its existing key:

```text
$agentic-customer-success-skill
```

For example:

```text
Use $agentic-customer-success-skill to choose and draft the right customer success artifact for an agentic development client relationship.
```

Then provide the verified account facts, the customer situation, the desired output path, and any approval owners. Do not omit human review before sending, escalating, or publishing an artifact.

## Using Other Harnesses

Harnesses other than Codex (such as Claude Code, Copilot CLI, Hermes, OpenClaw, OpenCode, or Pi) do not need to rely on `agents/openai.yaml` or Codex's `allow_implicit_invocation` policy.

To use this skill in another harness:

1. Select or activate the skill explicitly by its key `agentic-customer-success-skill` using that harness's skill selection mechanism (or load the full skill directory if the harness reads local skill folders).
2. Read and follow [../SKILL.md](../SKILL.md) as the source of truth for workflow, artifact selection, quality rules, consent boundaries, and approval gates.
3. Run the local renderer scripts from the skill root (`scripts/render_customer_success.py` and `scripts/render_pdf.py`) with verified inputs and a fresh output path.
4. Keep all `TBD` placeholders for unverified contacts or facts, and stop for human review before any external handoff, send, escalation, or publication.

## Full Checkout vs. Text-Only Bundles

A full GitHub checkout includes binary assets such as `assets/logo.png`, `assets/logo-dark.png`, and preview files in `assets/examples/` (`example.pdf`, `example.png`, `example.docx`). Text-only registry bundles may omit binary assets. If `assets/logo.png` is absent, `scripts/render_pdf.py` falls back to a vector `CT` monogram badge instead of failing.
