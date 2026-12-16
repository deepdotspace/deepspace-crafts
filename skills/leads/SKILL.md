---
name: leads
description: "Leads made with DeepSpace. The right people, with emails that land. Describe who you sell to. Your agent searches maps, company sites and social profiles, finds the decision maker, verifies the email, and hands back a scored list. Styles: Local businesses, Buying signals, Decision makers, B2B list, Competitor's audience, Influencers. Use when the user asks for leads or any of these styles."
---

# Leads

Describe who you sell to. Your agent searches maps, company sites and social profiles, finds the decision maker, verifies the email, and hands back a scored list.

## Before you start

Check that the DeepSpace CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Every model and data call runs through DeepSpace (`deepspace integrations invoke ...`) and is billed to the user's DeepSpace account at the provider's cost, so they need no fal, OpenAI, ElevenLabs, Apify or other provider keys.

## Styles

| Style | Looks like | Read next | Example prompt |
|---|---|---|---|
| Local businesses | From Google Maps, with owners | [styles/local-businesses/SKILL.md](styles/local-businesses/SKILL.md) | Find 200 dentists in Austin, with the owner's name and a verified email. |
| Buying signals | Companies hiring, raising, launching | [styles/buying-signals/SKILL.md](styles/buying-signals/SKILL.md) | Every morning, find companies that just raised money and are hiring marketers. |
| Decision makers | The person who signs | [styles/decision-makers/SKILL.md](styles/decision-makers/SKILL.md) | Find the head of marketing and their email at each of these 100 companies. |
| B2B list | Your ideal customer, at scale | [styles/b2b-list/SKILL.md](styles/b2b-list/SKILL.md) | Build a list of 500 US SaaS companies with 20 to 200 staff and their founders' emails. |
| Competitor's audience | Who engages with them | [styles/competitors-audience/SKILL.md](styles/competitors-audience/SKILL.md) | Find the people who commented on our competitor's last ten LinkedIn posts. |
| Influencers | Creators who fit your brand | [styles/influencers/SKILL.md](styles/influencers/SKILL.md) | Find 50 fitness creators with 10K to 100K followers and good engagement. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
