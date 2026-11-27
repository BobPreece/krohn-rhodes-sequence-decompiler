"""Pure-integer simulation, PRNG, and 1400x900 SVG rendering package."""

from simulator.prng import DEFAULT_SEED, SplitMix64, make_prng

_SVG_EXPORTS = {
    "CANVAS_HEIGHT",
    "CANVAS_WIDTH",
    "PALETTE",
    "SERIES_COLORS",
    "SvgCanvas",
    "SvgValidationError",
    "audit_svg_xml",
    "boxes_overlap",
    "centered_text_y",
    "circle_hits_box",
    "compute_text_bbox",
    "segment_hits_box",
    "text_width",
}

_WAVE1_EXPORTS = {
    "build_canonical_algebra_library": ("checkpoint_sweeps", "build_canonical_algebra_library"),
    "run_all_sweeps": ("checkpoint_sweeps", "run_all_sweeps"),
    "run_grand_tournament": ("grand_tournament", "run_grand_tournament"),
    "render_all_atlas": ("svg_atlas", "render_all_atlas"),
}

__all__ = [
    "DEFAULT_SEED",
    "SplitMix64",
    "make_prng",
    "CANVAS_HEIGHT",
    "CANVAS_WIDTH",
    "PALETTE",
    "SERIES_COLORS",
    "SvgCanvas",
    "SvgValidationError",
    "audit_svg_xml",
    "boxes_overlap",
    "centered_text_y",
    "circle_hits_box",
    "compute_text_bbox",
    "segment_hits_box",
    "text_width",
    "build_canonical_algebra_library",
    "run_all_sweeps",
    "run_grand_tournament",
    "render_all_atlas",
]


def __getattr__(name: str):
    if name in _SVG_EXPORTS:
        from simulator import svg_engine

        return getattr(svg_engine, name)
    if name in _WAVE1_EXPORTS:
        mod_name, attr_name = _WAVE1_EXPORTS[name]
        if mod_name == "checkpoint_sweeps":
            from simulator import checkpoint_sweeps as mod
        elif mod_name == "grand_tournament":
            from simulator import grand_tournament as mod
        else:
            from simulator import svg_atlas as mod
        return getattr(mod, attr_name)
    raise AttributeError(f"module 'simulator' has no attribute {name!r}")
