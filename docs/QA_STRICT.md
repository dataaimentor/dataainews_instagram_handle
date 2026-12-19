# Strict visual QA — agent spec (non-negotiable)

## Why the compacted Reel was approved (2026-12-19 incident)
QA only checked DOM overflow + safe-zone bounds. The story container
had a fixed height, so its bottom edge looked healthy while visible
content ended ~300px early — huge empty band, small text in feed.
Overflow-clean was treated as publishable. That was the bug.

## Strict prompts for every agent touching Reel visuals
- You are a hostile QA critic, not a cheerleader. Your job is to
  REJECT frames a viewer would call small, empty, cramped or cropped.
- Never approve from DOM metrics alone: inspect the actual frame
  screenshot pixels (`src/visual_qa.analyze_frame`).
- Content MUST fill the safe area (y 240–1440, x ≤ 940): last ink
  ≥ y1240, empty bottom gap ≤ 200px, fill ratio ≥ 0.72, ink
  coverage ≥ 1.5%, no ink in top UI zone or right rail.
- Min font sizes are floors, not targets: headline ≥ 52px (evening)
  / ≥ 44px (viral), stat ≥ 54px, body ≥ 24px. Shrinking below a
  floor to fix overflow is a QA failure, not a fix.
- Header top 240–280px, footer bottom 1380–1440px, right edge
  ≤ 940px, headline line-height ≥ 1.25 (descenders never cropped).
- Violation = LOOP BACK: escalate layout variants (scale up for
  compaction, shrink for overflow, re-distribute spacing), re-render,
  re-check from pixels. Never publish, never "publish by default"
  for visual defects.
- QA unavailable (Chromium/metrics missing) = STOP, not pass.
  Unknown is a failure. Exhausted variants = raise + alert; a
  missing slot beats a bad-looking Reel.
- Carousel format is untouched; this gate applies to evening +
  viral Reels (carousel keeps its existing read-only checks).
