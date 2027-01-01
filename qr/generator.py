from __future__ import annotations

from copy import deepcopy

import qrcode

from qr.renderer import render_matrix, render_svg


LEVELS = {
    "L": qrcode.constants.ERROR_CORRECT_L,
    "M": qrcode.constants.ERROR_CORRECT_M,
    "Q": qrcode.constants.ERROR_CORRECT_Q,
    "H": qrcode.constants.ERROR_CORRECT_H,
}


def local_decode(image):
    try:
        import zxingcpp
    except ImportError:
        return None, "Not tested", "Local decode is unavailable. Install zxing-cpp to enable scan checks."
    try:
        result = zxingcpp.read_barcode(image)
        decoded = result.text if result else None
        if decoded is None:
            return None, "Needs attention", "Local decode failed. Try higher contrast or simpler shapes."
        return decoded, "Decoded", ""
    except Exception:
        return None, "Needs attention", "Local decode failed. Try higher contrast or simpler shapes."


def _relative_luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(foreground: str, background: str) -> float:
    a, b = _relative_luminance(foreground), _relative_luminance(background)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def make_qr_object(data: str, settings: dict, has_logo: bool = False):
    effective_level = "H" if has_logo else settings["error_level"]
    qr = qrcode.QRCode(version=None, error_correction=LEVELS[effective_level], box_size=1, border=0)
    qr.add_data(data)
    qr.make(fit=True)
    return qr


def _prepare_settings(settings: dict) -> dict:
    prepared = deepcopy(settings)
    if prepared.get("finder_color_mode") == "inherit":
        prepared["finder_outer_color"] = prepared["foreground"]
        prepared["finder_center_color"] = prepared["foreground"]
        prepared["finder_ring_color"] = prepared["background"]
    return prepared


def build_qr_meta(data: str, settings: dict, logo=None):
    """Build QR image plus decode status, messages, contrast ratio, and matrix metadata."""
    prepared = _prepare_settings(settings)
    qr = make_qr_object(data, prepared, has_logo=logo is not None)
    image = render_matrix(qr, prepared, logo)
    decoded, decode_status, message = local_decode(image)
    if decode_status == "Decoded" and decoded == data:
        status = "Passed local decode test"
    elif decode_status == "Decoded":
        status = "Needs attention"
        message = "Local decode did not match the exact entered content."
    else:
        status = decode_status

    fg_contrast = contrast_ratio(prepared["foreground"], prepared["background"])
    if prepared.get("gradient_enabled"):
        fg_contrast = min(fg_contrast, contrast_ratio(prepared["gradient_color_2"], prepared["background"]))
    notes = [message] if message else []

    if fg_contrast < 4.5:
        notes.append(f"Contrast is {fg_contrast:.2f}:1 (below recommended 4.5:1).")
        if status == "Passed local decode test":
            status = "Needs attention"

    finder_contrast = contrast_ratio(prepared["finder_ring_color"], prepared["finder_outer_color"])
    if finder_contrast < 3.0:
        notes.append("Finder ring contrast is low; separate the outer and ring colours.")
        if status == "Passed local decode test":
            status = "Needs attention"

    if prepared["transparent"]:
        notes.append("Transparent background enabled — place over a bright, clean surface for reliable scans.")
    if logo is not None:
        notes.append("Logo mode automatically enforces High (30%) error correction.")
    elif prepared["logo_enabled"]:
        notes.append("Upload a PNG, JPG, or WebP logo file to embed it in the center.")
    if fg_contrast >= 4.5 and _relative_luminance(prepared["foreground"]) > _relative_luminance(prepared["background"]):
        notes.append("Light-on-dark polarity works on modern phones, though some legacy scanners prefer dark-on-light.")

    meta = {
        "contrast_ratio": round(fg_contrast, 2),
        "finder_contrast": round(finder_contrast, 2),
        "version": qr.version,
        "modules": qr.modules_count,
    }
    return image, status, decoded, " ".join(notes).strip(), meta, qr


def build_qr(data: str, settings: dict, logo=None):
    image, status, decoded, message, _meta, _qr = build_qr_meta(data, settings, logo)
    return image, status, decoded, message


def build_qr_svg(data: str, settings: dict, logo_data_uri: str | None = None, qr=None) -> str:
    prepared = _prepare_settings(settings)
    if qr is None:
        qr = make_qr_object(data, prepared, has_logo=bool(logo_data_uri))
    return render_svg(qr, prepared, logo_data_uri)
