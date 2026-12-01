from datetime import date
import re
from src.design_system import design_for_date, PALETTES, LAYOUTS

def test_daily_design_has_multiple_palettes():
    assert len(PALETTES) >= 6
    assert len({p['name'] for p in PALETTES}) == len(PALETTES)

def test_daily_layout_rotation_is_complete():
    a = design_for_date('2026-12-01')['layout_cycle']
    b = design_for_date('2026-12-02')['layout_cycle']
    assert set(a) == set(LAYOUTS)
    assert a != b

def test_palette_rotation_changes_by_day():
    assert design_for_date('2026-12-01')['palette']['name'] != design_for_date('2026-12-02')['palette']['name']
