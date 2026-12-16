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
| Studio photoshoot | Lit like a real shoot | [styles/studio-photoshoot/product-shots/SKILL.md](styles/studio-photoshoot/product-shots/SKILL.md) | Turn this product photo into a six-image studio photoshoot. |
| Static ads | Ready-to-run ad creatives | [styles/static-ads/product-ad-campaign/SKILL.md](styles/static-ads/product-ad-campaign/SKILL.md) | Make ten static ad creatives for this product, in our brand colours. |
| Marketplace listing | Amazon and Shopify sets | [styles/marketplace-listing/ecommerce-product-photography/SKILL.md](styles/marketplace-listing/ecommerce-product-photography/SKILL.md) | Make a full Amazon listing image set from this one product photo. |
| Virtual try-on | Your clothes on a model | [styles/virtual-try-on/SKILL.md](styles/virtual-try-on/SKILL.md) | Show this jacket on three different models, front and side. |
| Room redesign | Same room, new style | [styles/room-redesign/SKILL.md](styles/room-redesign/SKILL.md) | Redesign this living room photo in Japandi style, keeping the layout. |
| YouTube thumbnails | Click-worthy, on brand | [styles/youtube-thumbnails/SKILL.md](styles/youtube-thumbnails/SKILL.md) | Make three thumbnail options for my video titled "I tried 30 days without sugar". |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
