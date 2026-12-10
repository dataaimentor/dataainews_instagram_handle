# Data AI News — Daily carousel creative brief

Create exactly 10 distinct 1080×1350 JPEG slides (4:5), each under 8 MB, plus `caption.md`, `sources.md`, and `manifest.json`.

## Editorial
- Use current, source-grounded AI, data engineering and cloud developments.
- Prefer primary-source URLs; verify dates, product names and claims against the source text.
- Distinguish announcements, releases, research and opinion. Attribute company claims and allegations.
- Never invent facts, statistics, quotes, logos, product UI, maps or screenshots.
- Exactly 10 slides: cover; 8 story/explainer slides; useful wrap-up/CTA. If eight stories cannot pass evidence checks, fail closed rather than pad.

## Brand and design
- Use the official logo at `assets/data-ai-news-logo.jpeg`; never redraw, approximate or replace it with generated artwork. If missing/empty, stop and report the missing asset.
- Retain recognizable Data AI News navy, purple, white and pastel palette.
- First and last slides must prominently feature the official logo. Story slides use a small brand badge.
- Use the supplied reference folder `assets/carousel-reference/` for visual guidance.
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
