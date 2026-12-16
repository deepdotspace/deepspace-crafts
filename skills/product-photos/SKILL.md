---
name: product-photos
description: "Product photos made with DeepSpace. A studio photoshoot from one phone picture. Your agent cuts out the product, stages it in scenes that fit your brand, and returns a full set sized for your store, ads and marketplace listings. Styles: Studio photoshoot, Static ads, Marketplace listing, Virtual try-on, Room redesign, YouTube thumbnails. Use when the user asks for product photos or any of these styles."
---

# Product photos

Your agent cuts out the product, stages it in scenes that fit your brand, and returns a full set sized for your store, ads and marketplace listings.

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
| Studio photoshoot | Lit like a real shoot | [styles/studio-photoshoot/skills/product-shots/SKILL.md](styles/studio-photoshoot/skills/product-shots/SKILL.md) | Turn this product photo into a six-image studio photoshoot. |
| Static ads | Ready-to-run ad creatives | [styles/static-ads/skills/product-ad-campaign/SKILL.md](styles/static-ads/skills/product-ad-campaign/SKILL.md) | Make ten static ad creatives for this product, in our brand colours. |
| Marketplace listing | Amazon and Shopify sets | [styles/marketplace-listing/skills/ecommerce-product-photography/SKILL.md](styles/marketplace-listing/skills/ecommerce-product-photography/SKILL.md) | Make a full Amazon listing image set from this one product photo. |
| Virtual try-on | Your clothes on a model | [styles/virtual-try-on/skills/model-try-on/SKILL.md](styles/virtual-try-on/skills/model-try-on/SKILL.md) | Show this jacket on three different models, front and side. |
| Room redesign | Same room, new style | [styles/room-redesign/SKILL.md](styles/room-redesign/SKILL.md) | Redesign this living room photo in Japandi style, keeping the layout. |
| YouTube thumbnails | Click-worthy, on brand | [styles/youtube-thumbnails/higgsfield-youtube-thumbnail/SKILL.md](styles/youtube-thumbnails/higgsfield-youtube-thumbnail/SKILL.md) | Make three thumbnail options for my video titled "I tried 30 days without sugar". |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
