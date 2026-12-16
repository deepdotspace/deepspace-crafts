---
name: leads
description: "Leads made with DeepSpace. The right companies, and the people to contact. Describe who you sell to. Your agent searches Google Maps, LinkedIn, job boards and Instagram, finds the companies that fit and the people inside them, and hands back a clean list ready for outreach. Styles: Local businesses, Buying signals, Decision makers, B2B list, Competitor's audience, Influencers. Use when the user asks for leads or any of these styles."
---

# Leads

Describe who you sell to. Your agent searches Google Maps, LinkedIn, job boards and Instagram, finds the companies that fit and the people inside them, and hands back a clean list ready for outreach.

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
| Local businesses | From Google Maps, with owners | [styles/local-businesses/skills/apify-google-maps-leads/SKILL.md](styles/local-businesses/skills/apify-google-maps-leads/SKILL.md) | Find 200 dentists in Austin, with the owner's name and a verified email. |
| Buying signals | Companies hiring, raising, posting | [styles/buying-signals/skills/apify-buying-signal-detection/SKILL.md](styles/buying-signals/skills/apify-buying-signal-detection/SKILL.md) | Every week, find companies that just raised money and are hiring marketers. |
| Decision makers | The person who signs | [styles/decision-makers/skills/apify-linkedin-company-employees/SKILL.md](styles/decision-makers/skills/apify-linkedin-company-employees/SKILL.md) | Find the head of marketing at each of these 100 companies, with their LinkedIn profile. |
| B2B list | Your ideal customer, at scale | [styles/b2b-list/skills/perfect-company-list/SKILL.md](styles/b2b-list/skills/perfect-company-list/SKILL.md) | Build a list of every US SaaS company with 20 to 200 staff that fits our ideal customer. |
| Competitor's audience | Who engages with them | [styles/competitors-audience/skills/competitor-engagers/SKILL.md](styles/competitors-audience/skills/competitor-engagers/SKILL.md) | Find the people who commented on our competitor's last ten LinkedIn posts. |
| Influencers | Who does paid posts for which brand | [styles/influencers/skills/apify-influencer-brand-collabs/SKILL.md](styles/influencers/skills/apify-influencer-brand-collabs/SKILL.md) | Find the Instagram creators doing paid posts for our biggest competitor. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
