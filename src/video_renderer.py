"""Video rendering entry points for the Data AI News reel pipeline.

The motion-graphic renderer lives in reel_renderer.py; this module is
the stable import surface used by scripts/run_pipeline.py and also
exposes the reel cover renderer.
"""
from .reel_renderer import render
from .render_carousel import render_reel_cover

__all__ = ["render", "render_reel_cover"]
