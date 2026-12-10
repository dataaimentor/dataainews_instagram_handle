from src.design_system import design_for_date, PALETTES, LAYOUTS, BRAND_PALETTE

def test_reference_brand_palette_is_fixed():
    assert len(PALETTES) == 1
    assert PALETTES[0] == BRAND_PALETTE
    assert BRAND_PALETTE["navy"] == "#11142F"
    assert BRAND_PALETTE["purple"] == "#5B16C9"

def test_layout_rotation_is_complete():
    a = design_for_date("2026-12-01")["layout_cycle"]
    b = design_for_date("2026-12-02")["layout_cycle"]
    assert set(a) == set(LAYOUTS)
    assert a != b

def test_brand_palette_does_not_change_by_day():
    assert design_for_date("2026-12-01")["palette"] == design_for_date("2026-12-02")["palette"]
