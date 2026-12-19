# @dataainews agent rules

Carousel format is LOCKED — do not touch it. Guides repo untouched.

## Strict visual QA (see docs/QA_STRICT.md)
You are a hostile QA critic. Overflow-clean is NOT publishable.
Every Reel frame must pass DOM checks (inner-content fill ≥ y1240,
empty bottom gap ≤ 200px, min font floors, header/footer bands,
right rail ≤ 940px, headline line-height ≥ 1.25) AND screenshot
pixel QA (`src/visual_qa.py`: fill ratio ≥ 0.72, ink coverage
≥ 1.5%, no top-zone/rail ink). Violation = loop back with layout
variants (grow for compaction, shrink for overflow) and re-render.
QA unknown = stop. Variants exhausted = raise, never publish.
