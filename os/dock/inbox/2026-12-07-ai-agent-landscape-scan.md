---
type: source-draft
tags: [landscape, competitors, memory, deep-research, planning, grilling]
captured: 2026-12-07
method: web search (standard mode), search-result snippets only — pages not opened end to end
verification: unverified — mostly secondary coverage; check primary pages before any claim goes load-bearing
question: Is Bearing's thesis (grill -> chart -> research, "remembers why you decided") still distinct as of Dec 2026?
---

# AI agent landscape vs. Bearing — scan, 2026-12-07

Each Bearing stage/principle, checked against what Claude, ChatGPT, Gemini and others
now ship.

## Principle 3 — "remembers why you decided" → commoditized

- **ChatGPT:** memory synthesis ("Dreaming"); timeline on OpenAI's page: saved memories
  (2024) → Dreaming V0 (2025) → Dreaming V3 (2026). Project-only memory exists.
  https://openai.com/index/chatgpt-memory-dreaming · https://help.openai.com/en/articles/8590148-memory-and-projects
- **Claude:** memory across chat + Cowork, user can read/edit/delete (changelog, Aug 25 2026);
  memory stored as categorized entries (Jul 2026); each project has its own memory space.
  https://claude.com/changelog?feature=memory · https://claude.com/changelog/memory-as-entries ·
  https://techcrunch.com/2026/08/25/claude-cowork-finally-remembers-what-you-told-the-app-in-chat/
- **Perplexity, Microsoft Copilot:** memory shipped (secondary coverage).
  https://yourstory.com/ai-story/perplexity-memory-ai-assistants

## Stage 3 — research → commoditized

- **ChatGPT deep research:** MCP/app connectors + restrict to trusted sites (Feb 10 2026).
  https://openai.com/index/introducing-deep-research/
- **Gemini Deep Research:** shows an editable research plan before it starts ("Edit plan" /
  "Start research"); can search Gmail/Drive/Chat. https://gemini.google/overview/deep-research/
- **Perplexity / Grok / Copilot Researcher:** all ship deep research; Copilot's *free* deep
  research reported retiring from Aug 18 2026 (secondary).
  https://www.tomsguide.com/ai/microsoft-copilots-free-deep-research-ai-tool-is-going-away-these-are-the-7-best-free-alternatives

## Stage 2 — chart/plan → commoditized for code, thin for non-code

- Every major coding agent has plan mode; spec-driven development is a settled category
  (GitHub Spec Kit — free, MIT, 30+ agents; AWS Kiro — paid; OpenSpec; BMAD).
  https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html ·
  https://github.blog/ai-and-ml/github-copilot/spec-driven-development-with-ai-get-started-with-a-new-open-source-toolkit/
- Noted gap: "with Claude Code, you approve the plan and it codes, and then the plan is gone."
  https://glukhov.org/ai-devtools/ai-coding-assistants/spec-kit-vs-kiro-vs-claude-code/
- No equivalent found for **non-code** plans (ventures, decisions). Absence in a search is
  not proof of absence.

## Stage 1 — grilling → available free, one install

- Bearing's `grilling.md` is forked from mattpocock/skills. That skill (`grill-me` →
  `grilling`) is now widely listed and installable as a plugin
  (`mattpocock-skills@claude-plugins-official`, per directories).
  https://claudemarketplaces.com/blog/matt-pocock-skills · https://www.aihero.dev/use-the-grill-me-skill-k029d
- Big three ship Socratic "ask, don't answer" modes — but for **learning**, not planning:
  ChatGPT Study Mode, Claude Learning Mode, Gemini Guided Learning.
  https://pearson.com/international-schools/international-schools-blog/2026/02/what-is-gemini_s-guided-learning-and-chatgpts-study-mode-.html

## Adjacent — idea validators → crowded, and the opposite philosophy

- IdeaProof ("AI market analysis in 120s"), IdeaCheck ("tears apart your idea … in 60
  seconds"), ValidMyIdea (launched Jul 2026). They *generate verdicts fast*; reviewers flag
  surface-level analysis. https://www.ideaproof.io/ · https://www.producthunt.com/p/ideacheck-2

## What did not turn up anywhere

A tool that (a) makes the human decide, (b) keeps a persistent map where the unknowns are
first-class, and (c) points research at those unknowns specifically — for non-code plans,
portable across ChatGPT/Claude/Gemini. Each piece exists separately; the combination was
not found.

## Open questions this scan does not answer

- Whether ChatGPT deep research's clarifying questions count as "grilling" (one secondary source only).
- Gemini's standalone memory/personal-context feature (not covered by results).
- Whether anyone ships a "decision log with open questions" for non-code planning.
