# Data AI News — Daily carousel creative brief

Create exactly 10 distinct 1080×1350 JPEG slides (4:5), each under 8 MB, plus `caption.md`, `sources.md`, and `manifest.json`.

## Editorial
- Use current, source-grounded AI, data engineering and cloud developments.
- Prefer primary-source URLs; verify dates, product names and claims against the source text.
- Distinguish announcements, releases, research and opinion. Attribute company claims and allegations.
- Never invent facts, statistics, quotes, logos, product UI, maps or screenshots.
- Exactly 10 slides: cover; 8 story/explainer slides; useful wrap-up/CTA. If eight stories cannot pass evidence checks, fail closed rather than pad.

## Brand and design — follow the supplied reference identity
- Use the official mascot logo supplied by the user at `assets/data-ai-news-logo.jpeg`; never redraw, approximate, regenerate or substitute it. Preserve its aspect ratio and use contain-fit, not crop. If missing/empty, stop and report the missing asset.
- The supplied nine reference slides are the visual source of truth: cover, Anthropic, OpenAI safety, Amazon, NVIDIA, Google opt-out, OpenAI/Apple, Spark, and closing CTA. Slide 9 was not supplied; do not fabricate a reference for it.
- Preserve the recognizable reference language: clean white canvas, thin navy rounded outlines, handwritten/editorial purple headlines, small mascot/logo badge at the top of story slides, compact dark category/date pill, pastel sticky-note cards and infographic panels, lavender “Why it matters” takeaway strip, and small source/date footer.
- Cover and final CTA must feature the full mascot logo prominently. Story slides should use the small logo badge rather than a large repeated logo.
- Retain navy, vivid purple, white, lavender and restrained pastel accents from the references. Avoid unrelated palettes.
- Use the reference images in `assets/carousel-reference/` as inspiration for brand details, not as templates to copy verbatim.
- Keep the reference identity while honouring the dynamic composition requirement below: rotate full-bleed/hero, split, timeline, diagram, comparison, modular cards and other story-appropriate layouts. Do not force every story into the same bordered rectangle or pastel-card arrangement.
- Where a slide uses a diagram, keep the navy-outline / purple-label / pastel-node visual language. Use the lavender takeaway strip and source/date footer consistently across story slides.
- Cover must be genuinely different from recent covers. Inspect recent packages/manifests in `published/` and avoid repeating their composition, hero concept, headline treatment or accent arrangement.
- Every slide needs a purposeful composition; do not repeat one template across all story slides. Select from full-bleed hero, split-screen, central diagram, vertical pipeline, modular grid, timeline, comparison, geographic callout (only when locations matter), evidence-backed chart, quote/stat callout, logo ecosystem map, layered cards, sticker/cutout collage and bold typography.
- Match visual form to the story. Use charts only for source-backed quantitative data, maps only for real geographic relationships, and product UI only from supplied authentic assets. Otherwise use neutral labels and original explanatory diagrams.
- Keep typography, spacing, contrast and brand marks coherent. Text must be concise and legible on mobile. Do not crop text or logos.

## Required slide content
1. Cover: daily-specific visual concept, strong headline, concise hook and selected story teasers.
2–9. Eight distinct story/explainer slides: category/date, headline, short factual summary, purposeful visual, concise details, why-it-matters takeaway, source attribution and date.
10. CTA: official logo, “Which story surprised you?”, ask for slide number, save/share prompts and follow Data AI News.

## Output contract
- Save to `published/YYYY-MM-DD/`: `slide-01.jpg` … `slide-10.jpg`, `caption.md`, `sources.md`, `manifest.json`.
- Caption must be tailored to the edition, include a natural @dataaimentor mention, relevant hashtags and CTA.
- sources.md must contain direct source URLs and identify primary vs secondary sources.
- manifest.json must include date, slide order, dimensions, byte sizes, story-to-source mapping, chosen composition per slide, logo asset path and validation results.
- Validate exactly 10 JPEGs, 1080×1350, under 8 MB each, and check all required text/logo bounds before accepting the package.
- Publishing is a separate gated stage. Validate each public raw GitHub URL and its JPEG content before creating an Instagram carousel. Publish only to Instagram account ID 17841425177826289 (@dataainews), never @dataaimentor. Verify the final publish result and permalink. Any missing logo, failed image, inaccessible URL, wrong account, API error or incomplete carousel means no publication.
