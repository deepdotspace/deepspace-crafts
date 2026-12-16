# Xiaohongshu Outline Template

Template for generating infographic series outlines with layout specifications.

## File Naming

Outline files use strategy identifier in the name:
- `outline-strategy-a.md` - Story-driven variant
- `outline-strategy-b.md` - Information-dense variant
- `outline-strategy-c.md` - Visual-first variant
- `outline.md` - Final selected (copied from chosen variant)

## Image File Naming

Images use meaningful slugs for readability:
```
NN-{type}-[slug].png
NN-{type}-[slug].md (in prompts/)
```

| Type | Usage |
|------|-------|
| `cover` | First image (cover) |
| `content` | Middle content images |
| `ending` | Last image |

**Examples**:
- `01-cover-ai-tools.png`
- `02-content-why-ai.png`
- `03-content-chatgpt.png`
- `04-content-midjourney.png`
- `05-content-notion-ai.png`
- `06-ending-summary.png`

**Slug rules**:
- Derived from image content (kebab-case)
- Must be unique within the series
- Keep short but descriptive (2-4 words)

## Layout Selection Guide

### Density-Based Layouts

| Layout | When to Use | Info Points | Whitespace |
|--------|-------------|-------------|------------|
| sparse | Covers, quotes, impact statements | 1-2 | 60-70% |
| balanced | Standard content, tutorials | 3-4 | 40-50% |
| dense | Knowledge cards, cheat sheets | 5-8 | 20-30% |

### Structure-Based Layouts

| Layout | When to Use | Structure |
|--------|-------------|-----------|
| list | Rankings, checklists, steps | Numbered/bulleted vertical |
| comparison | Before/after, pros/cons | Left vs right split |
| flow | Processes, timelines | Connected nodes with arrows |

### Position-Based Recommendations

| Position | Recommended | Reasoning |
|----------|-------------|-----------|
| Cover | sparse | Maximum impact, clear title |
| Setup | balanced | Context without overwhelming |
| Core | balanced/dense/list | Match content density |
| Payoff | balanced/list | Clear takeaways |
| Ending | sparse | Clean CTA, memorable |

## Outline Format

```markdown
# Xiaohongshu Infographic Series Outline

---
strategy: a  # a, b, or c
name: Story-Driven
style: notion
default_layout: dense
image_count: 6
generated: YYYY-MM-DD HH:mm
---

## Image 1 of 6

**Position**: Cover
**Layout**: sparse
**Hook**: Every busy professional needs this!
**Slug**: ai-tools
**Filename**: 01-cover-ai-tools.png

**Text Content**:
- Title: "5 AI Tools That Double Your Output"
- Subtitle: Tested and approved. Save this!

**Visual Concept**:
Tech background, AI tool icons orbiting a big central title,
neon blue on a dark background, futuristic feel

**Swipe Hook**: The first one is a game changer👇

---

## Image 2 of 6

**Position**: Content
**Layout**: balanced
**Core Message**: Why you need AI tools
**Slug**: why-ai
**Filename**: 02-content-why-ai.png

**Text Content**:
- Title: "Why use AI?"
- Points:
  - Automate repetitive work
  - Never get stuck on ideas
  - 10x more efficient

**Visual Concept**:
Split comparison: an exhausted worker on the left, a relaxed person using AI on the right
Tech line decorations, clean and punchy

**Swipe Hook**: Now for the tools👇

---

## Image 3 of 6

**Position**: Content
**Layout**: dense
**Core Message**: How to use ChatGPT
**Slug**: chatgpt
**Filename**: 03-content-chatgpt.png

**Text Content**:
- Title: "ChatGPT"
- Subtitle: The all-round AI assistant
- Points:
  - Copywriting: give it a frame, get a draft in seconds
  - Editing: polish, translate, summarize
  - Coding: write code, find bugs
  - Learning: explain concepts, make practice quizzes

**Visual Concept**:
ChatGPT logo in the center with features radiating outward
Dark tech background with neon green accents

**Swipe Hook**: The next one is for creatives👇

---

## Image 4 of 6

**Position**: Content
**Layout**: dense
**Core Message**: Image making with Midjourney
**Slug**: midjourney
**Filename**: 04-content-midjourney.png

**Text Content**:
- Title: "Midjourney"
- Subtitle: The AI art powerhouse
- Points:
  - Describe it, get an image in seconds
  - Any style: photo / illustration / 3D
  - Covers, avatars, assets
  - Be a designer without drawing skills

**Visual Concept**:
A few Midjourney images in different styles
Picture-frame and canvas decorations

**Swipe Hook**: One more productivity gem👇

---

## Image 5 of 6

**Position**: Content
**Layout**: balanced
**Core Message**: Notes with Notion AI
**Slug**: notion-ai
**Filename**: 05-content-notion-ai.png

**Text Content**:
- Title: "Notion AI"
- Subtitle: Your smart note assistant
- Points:
  - Summarize long articles
  - Brainstorm ideas
  - Organize meeting notes

**Visual Concept**:
Notion-like interface style, clean black and white
Before/after comparison of tidied notes

**Swipe Hook**: Let's wrap up👇

---

## Image 6 of 6

**Position**: Ending
**Layout**: sparse
**Core Message**: Summary and engagement
**Slug**: summary
**Filename**: 06-ending-summary.png

**Text Content**:
- Title: "Tools are just tools"
- Subtitle: What matters is using them!
- CTA: Save for later | Share with a friend who needs it
- Interaction: Which one do you use most? Tell me in the comments👇

**Visual Concept**:
Clean background, big title
Engagement prompt at the bottom
Save/share icons

---
```

## Swipe Hook Strategies

Each image should end with a hook for the next:

| Strategy | Example |
|----------|---------|
| Teaser | "The first one is a game changer👇" |
| Numbering | "Here comes number 2👇" |
| Superlative | "The next one is even better👇" |
| Question | "Guess what's next?👇" |
| Promise | "The last one is the most useful👇" |
| Urgency | "Here's the most important one👇" |

## Strategy Differentiation

Three strategies should differ meaningfully:

| Strategy | Focus | Structure | Page Count |
|----------|-------|-----------|------------|
| A: Story-Driven | Emotional, personal | Hook→Problem→Discovery→Experience→Conclusion | 4-6 |
| B: Information-Dense | Factual, structured | Core→Info Cards→Comparison→Recommendation | 3-5 |
| C: Visual-First | Atmospheric, minimal text | Hero→Details→Lifestyle→CTA | 3-4 |

**Example for "AI tool recommendations"**:
- `outline-strategy-a.md`: Warm + Balanced - Personal journey with AI
- `outline-strategy-b.md`: Notion + Dense - Knowledge card style
- `outline-strategy-c.md`: Minimal + Sparse - Sleek tech aesthetic
