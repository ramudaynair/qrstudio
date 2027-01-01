from __future__ import annotations

import re
from urllib.parse import urlparse


PALETTES = {
    "Studio Rose": {"foreground": "#D6337A", "background": "#FFFFFF"},
    "Reference Pink": {"foreground": "#F36EAD", "background": "#FFFFFF"},
    "Bubblegum": {"foreground": "#C2185B", "background": "#FFF4FA"},
    "Violet Ink": {"foreground": "#5B21B6", "background": "#FFFFFF"},
    "Ocean": {"foreground": "#0369A1", "background": "#F0F9FF"},
    "Forest": {"foreground": "#047857", "background": "#ECFDF5"},
    "Mono": {"foreground": "#111827", "background": "#FFFFFF"},
    "Midnight": {"foreground": "#FFFFFF", "background": "#0F172A"},
}

DESIGN_PRESETS = {
    "Studio Rose": {
        "foreground": "#D6337A",
        "background": "#FFFFFF",
        "module_shape": "soft",
        "module_roundness": 85,
        "finder_shape": "squircle",
        "finder_inner_shape": "squircle",
        "finder_center_shape": "squircle",
        "alignment_style": "default",
        "gradient_enabled": False,
        "gradient_color_2": "#6D28D9",
    },
    "Berry Fade": {
        "foreground": "#D6337A",
        "background": "#FFFFFF",
        "module_shape": "soft",
        "module_roundness": 90,
        "finder_shape": "squircle",
        "finder_inner_shape": "squircle",
        "finder_center_shape": "circle",
        "alignment_style": "default",
        "gradient_enabled": True,
        "gradient_color_2": "#6D28D9",
    },
    "Minimal Rounded": {
        "foreground": "#111827",
        "background": "#FFFFFF",
        "module_shape": "rounded",
        "module_roundness": 65,
        "finder_shape": "rounded",
        "finder_inner_shape": "rounded",
        "finder_center_shape": "rounded",
        "alignment_style": "default",
        "gradient_enabled": False,
        "gradient_color_2": "#374151",
    },
    "Soft Dots": {
        "foreground": "#5B21B6",
        "background": "#FFFFFF",
        "module_shape": "circle",
        "module_roundness": 100,
        "finder_shape": "circle",
        "finder_inner_shape": "circle",
        "finder_center_shape": "circle",
        "alignment_style": "dots",
        "gradient_enabled": False,
        "gradient_color_2": "#D6337A",
    },
    "Classy Leaf": {
        "foreground": "#047857",
        "background": "#FFFFFF",
        "module_shape": "rounded-rect",
        "module_roundness": 80,
        "finder_shape": "squircle",
        "finder_inner_shape": "squircle",
        "finder_center_shape": "circle",
        "alignment_style": "rounded",
        "gradient_enabled": False,
        "gradient_color_2": "#0F766E",
    },
    "Vertical Flow": {
        "foreground": "#3730A3",
        "background": "#FFFFFF",
        "module_shape": "vertical-pill",
        "module_roundness": 80,
        "finder_shape": "rounded",
        "finder_inner_shape": "rounded",
        "finder_center_shape": "rounded",
        "alignment_style": "default",
        "gradient_enabled": False,
        "gradient_color_2": "#7C3AED",
    },
    "Classic Mono": {
        "foreground": "#111111",
        "background": "#FFFFFF",
        "module_shape": "square",
        "module_roundness": 0,
        "finder_shape": "square",
        "finder_inner_shape": "square",
        "finder_center_shape": "square",
        "alignment_style": "default",
        "gradient_enabled": False,
        "gradient_color_2": "#111111",
    },
    "Midnight": {
        "foreground": "#FFFFFF",
        "background": "#0F172A",
        "module_shape": "soft",
        "module_roundness": 80,
        "finder_shape": "squircle",
        "finder_inner_shape": "squircle",
        "finder_center_shape": "squircle",
        "alignment_style": "default",
        "gradient_enabled": False,
        "gradient_color_2": "#E879F9",
    },
}


def _hex(form, name, default):
    value = form.get(name, default).strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Enter a valid 6-digit HEX value for {name.replace('_', ' ')}.")
    return value.upper()


def validate_request(form):
    data = form.get("data", "").strip()
    mode = form.get("input_mode", "url")
    if not data:
        raise ValueError("Enter a URL or switch to text mode to generate a QR code.")
    if len(data.encode("utf-8")) > 2048:
        raise ValueError("The content must be 2048 bytes or fewer.")
    if mode == "url":
        parsed = urlparse(data)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
            raise ValueError("Enter a complete http or https URL, such as https://example.com.")
    elif mode != "text":
        raise ValueError("Choose URL or text mode.")

    choices = {
        "module_shape": {"square", "rounded", "circle", "rounded-rect", "vertical-pill", "horizontal-pill", "soft"},
        "finder_shape": {"square", "rounded", "squircle", "circle", "custom"},
        "finder_inner_shape": {"square", "rounded", "squircle", "circle", "custom"},
        "finder_center_shape": {"square", "rounded", "squircle", "circle", "custom"},
        "alignment_style": {"default", "rounded", "dots"},
        "error_level": {"L", "M", "Q", "H"},
        "finder_color_mode": {"inherit", "custom"},
        "logo_plate_shape": {"rounded", "circle", "none"},
    }
    defaults = {
        "module_shape": "soft",
        "finder_shape": "squircle",
        "finder_inner_shape": "squircle",
        "finder_center_shape": "squircle",
        "alignment_style": "default",
        "error_level": "H",
        "finder_color_mode": "inherit",
        "logo_plate_shape": "rounded",
    }
    settings = {}
    for name, valid in choices.items():
        value = form.get(name, defaults[name])
        if value not in valid:
            raise ValueError(f"Unsupported {name.replace('_', ' ')} setting.")
        settings[name] = value

    try:
        size = int(form.get("resolution", "1200"))
        margin = int(form.get("margin", "4"))
        radius = int(form.get("finder_radius", "30"))
        roundness = int(form.get("module_roundness", "85"))
        logo_size = int(form.get("logo_size", "16"))
        gradient_angle = int(form.get("gradient_angle", "135"))
    except ValueError:
        raise ValueError("Size, margin, angle, and roundness settings must be whole numbers.") from None
    if size not in (512, 800, 1200, 1600, 2000):
        raise ValueError("Choose one of the listed export sizes.")
    if not 2 <= margin <= 8:
        raise ValueError("Quiet zone must be between 2 and 8 modules.")
    if not 0 <= radius <= 50:
        raise ValueError("Corner radius must be between 0 and 50.")
    if not 0 <= roundness <= 100:
        raise ValueError("Module roundness must be between 0 and 100.")
    if not 8 <= logo_size <= 24:
        raise ValueError("Logo size must be between 8% and 24%.")
    gradient_angle = gradient_angle % 360

    fg = _hex(form, "foreground", "#D6337A")
    bg = _hex(form, "background", "#FFFFFF")
    settings.update({
        "foreground": fg,
        "background": bg,
        "finder_color_mode": settings["finder_color_mode"],
        "finder_outer_color": _hex(form, "finder_outer_color", fg),
        "finder_ring_color": _hex(form, "finder_ring_color", bg),
        "finder_center_color": _hex(form, "finder_center_color", fg),
        "resolution": size,
        "margin": margin,
        "finder_radius": radius,
        "module_roundness": roundness,
        "logo_size": logo_size,
        "transparent": form.get("transparent") == "1",
        "logo_plate": form.get("logo_plate", "1") == "1",
        "logo_enabled": form.get("logo_enabled") == "1",
        "gradient_enabled": form.get("gradient_enabled") == "1",
        "gradient_color_2": _hex(form, "gradient_color_2", "#6D28D9"),
        "gradient_angle": gradient_angle,
    })
    if settings["finder_color_mode"] == "inherit":
        settings["finder_outer_color"] = settings["foreground"]
        settings["finder_center_color"] = settings["foreground"]
        settings["finder_ring_color"] = settings["background"]
    warnings = []
    return data, settings, warnings
