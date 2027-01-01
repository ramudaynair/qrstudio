from __future__ import annotations

import math
from xml.sax.saxutils import escape as xml_escape

from PIL import Image, ImageDraw


# Match python-qrcode's 4x supersampling factor for crisp antialiased curves.
SUPERSAMPLE = 4


def _is_finder_cell(x: int, y: int, n: int) -> bool:
    return (
        (x < 7 and y < 7)
        or (x >= n - 7 and y < 7)
        or (x < 7 and y >= n - 7)
    )


def _finder_eyes(n: int) -> list[tuple[int, int]]:
    return [(0, 0), (n - 7, 0), (0, n - 7)]


def _alignment_cells(qr) -> set[tuple[int, int]]:
    from qrcode.util import pattern_position

    n = qr.modules_count
    eyes = _finder_eyes(n)
    cells: set[tuple[int, int]] = set()
    for cx in pattern_position(qr.version):
        for cy in pattern_position(qr.version):
            if any(left - 1 <= cx <= left + 7 and top - 1 <= cy <= top + 7 for left, top in eyes):
                continue
            for y in range(cy - 2, cy + 3):
                for x in range(cx - 2, cx + 3):
                    cells.add((x, y))
    return cells


def role_map(qr):
    """Label QR function cells; finder patterns are always rendered separately."""
    n = qr.modules_count
    roles = [["data" for _ in range(n)] for _ in range(n)]
    eyes = _finder_eyes(n)
    for left, top in eyes:
        for y in range(top, top + 7):
            for x in range(left, left + 7):
                roles[y][x] = "finder"
    for x in range(8, n - 8):
        roles[6][x] = "timing"
        roles[x][6] = "timing"
    for x, y in _alignment_cells(qr):
        roles[y][x] = "alignment"
    return roles, eyes


def _logo_metrics(n: int, cell: float, settings: dict) -> tuple[float, float, str]:
    core_width = n * cell
    logo_width = max(1.0, core_width * settings["logo_size"] / 100.0)
    plate_shape = settings.get("logo_plate_shape", "rounded")
    if settings.get("logo_plate", True) and plate_shape != "none":
        # Tighter, cleaner breathing room around the logo (1.28x instead of bulky 1.45x).
        plate_width = logo_width * 1.28
    else:
        plate_width = logo_width
    return logo_width, plate_width, plate_shape


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _rounded_rect_svg_path(
    x: float,
    y: float,
    w: float,
    h: float,
    rtl: float,
    rtr: float,
    rbr: float,
    rbl: float,
) -> str:
    """Build an SVG path for a rectangle with independent per-corner radii."""
    lim = min(w, h) / 2.0
    rtl = max(0.0, min(lim, rtl))
    rtr = max(0.0, min(lim, rtr))
    rbr = max(0.0, min(lim, rbr))
    rbl = max(0.0, min(lim, rbl))

    def fmt(v: float) -> str:
        return f"{v:.3f}".rstrip("0").rstrip(".") or "0"

    parts = [f"M{fmt(x + rtl)},{fmt(y)}"]
    parts.append(f"H{fmt(x + w - rtr)}")
    if rtr > 0:
        parts.append(f"A{fmt(rtr)},{fmt(rtr)} 0 0 1 {fmt(x + w)},{fmt(y + rtr)}")
    parts.append(f"V{fmt(y + h - rbr)}")
    if rbr > 0:
        parts.append(f"A{fmt(rbr)},{fmt(rbr)} 0 0 1 {fmt(x + w - rbr)},{fmt(y + h)}")
    parts.append(f"H{fmt(x + rbl)}")
    if rbl > 0:
        parts.append(f"A{fmt(rbl)},{fmt(rbl)} 0 0 1 {fmt(x)},{fmt(y + h - rbl)}")
    parts.append(f"V{fmt(y + rtl)}")
    if rtl > 0:
        parts.append(f"A{fmt(rtl)},{fmt(rtl)} 0 0 1 {fmt(x + rtl)},{fmt(y)}")
    parts.append("Z")
    return "".join(parts)


def _module_corner_radii(
    shape: str,
    roundness: int,
    n_on: bool,
    e_on: bool,
    s_on: bool,
    w_on: bool,
    cell: float,
) -> tuple[float, float, float, float]:
    """Neighbor-aware corner radii following qr-code-styling / python-qrcode logic."""
    t = max(0.0, min(100.0, float(roundness))) / 100.0
    if shape == "square":
        return 0.0, 0.0, 0.0, 0.0
    if shape == "rounded":
        # Keep max radius clearly shy of a full circle (0.5) so Rounded != Dots.
        base = cell * (0.06 + 0.31 * t)
        return (
            0.0 if (n_on or w_on) else base,
            0.0 if (n_on or e_on) else base,
            0.0 if (s_on or e_on) else base,
            0.0 if (s_on or w_on) else base,
        )
    if shape == "soft":
        # Organic/liquid: exposed corners round all the way up to 0.50 (smooth capsules & drops)
        # while shared edges remain flat so adjacent modules fuse cleanly at full width.
        base = cell * (0.14 + 0.36 * t)
        return (
            0.0 if (n_on or w_on) else base,
            0.0 if (n_on or e_on) else base,
            0.0 if (s_on or e_on) else base,
            0.0 if (s_on or w_on) else base,
        )
    if shape == "rounded-rect":
        # Classy / leaf style: asymmetric diagonal curves (qr-code-styling classy-rounded).
        base = cell * (0.20 + 0.28 * t)
        # Top-left and bottom-right get prominent curve when exposed; top-right/bottom-left stay crisp.
        return (
            0.0 if (n_on or w_on) else base,
            0.0 if (n_on or e_on) else base * 0.22,
            0.0 if (s_on or e_on) else base,
            0.0 if (s_on or w_on) else base * 0.22,
        )
    if shape == "vertical-pill":
        base = cell * 0.38
        return (
            0.0 if n_on else base,
            0.0 if n_on else base,
            0.0 if s_on else base,
            0.0 if s_on else base,
        )
    if shape == "horizontal-pill":
        base = cell * 0.38
        return (
            0.0 if w_on else base,
            0.0 if e_on else base,
            0.0 if e_on else base,
            0.0 if w_on else base,
        )
    return 0.0, 0.0, 0.0, 0.0


def _shape_radius_ratio(shape: str, custom_radius: int = 30) -> float:
    if shape == "square":
        return 0.0
    if shape == "rounded":
        return 0.24
    if shape == "squircle":
        return 0.33
    if shape == "circle":
        return 0.5
    if shape == "custom":
        return max(0.0, min(50.0, float(custom_radius))) / 100.0
    return 0.24


def _draw_rounded_rect_pil(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    w: float,
    h: float,
    rtl: float,
    rtr: float,
    rbr: float,
    rbl: float,
    fill,
    overlap: float = 0.0,
) -> None:
    """Draw a seamless per-corner rounded rectangle via polygon/arcs in Pillow."""
    # Optional tiny overlap prevents sub-pixel hairline seams between connected modules.
    x0 = x - overlap
    y0 = y - overlap
    x1 = x + w + overlap
    y1 = y + h + overlap
    if rtl <= 0.5 and rtr <= 0.5 and rbr <= 0.5 and rbl <= 0.5:
        draw.rectangle((x0, y0, x1, y1), fill=fill)
        return
    if abs(rtl - rtr) < 0.5 and abs(rtr - rbr) < 0.5 and abs(rbr - rbl) < 0.5:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=rtl, fill=fill)
        return

    # Build smooth polygon points for asymmetric per-corner radii.
    lim = min(x1 - x0, y1 - y0) / 2.0
    rtl = max(0.0, min(lim, rtl))
    rtr = max(0.0, min(lim, rtr))
    rbr = max(0.0, min(lim, rbr))
    rbl = max(0.0, min(lim, rbl))
    pts: list[tuple[float, float]] = []

    def arc(cx: float, cy: float, r: float, start_deg: float, end_deg: float) -> None:
        if r <= 0.4:
            rad = math.radians(start_deg)
            pts.append((cx + r * math.cos(rad), cy + r * math.sin(rad)))
            return
        steps = max(6, int(r * 0.45))
        for i in range(steps + 1):
            ang = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

    # Clockwise from top-left corner
    arc(x0 + rtl, y0 + rtl, rtl, 180, 270)
    arc(x1 - rtr, y0 + rtr, rtr, 270, 360)
    arc(x1 - rbr, y1 - rbr, rbr, 0, 90)
    arc(x0 + rbl, y1 - rbl, rbl, 90, 180)
    draw.polygon(pts, fill=fill)


def _draw_concave_fillets_pil(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    cell: float,
    r: float,
    corners: tuple[bool, bool, bool, bool],
    fill,
    bg_cut,
) -> None:
    """Add smooth concave liquid fillets on inner L-junctions of empty cells."""
    tl, tr, br, bl = corners
    if r <= 0.8:
        return
    steps = max(6, int(r * 0.5))

    def draw_fillet(vx: float, vy: float, sx: float, sy: float) -> None:
        # vx, vy is the corner vertex inside the empty cell; sx, sy point inward.
        cx = vx + sx * r
        cy = vy + sy * r
        pts = [(vx, vy), (vx + sx * r, vy)]
        # Arc from (vx + sx*r, vy) to (vx, vy + sy*r) around center (cx, cy).
        a0 = math.atan2(vy - cy, (vx + sx * r) - cx)
        a1 = math.atan2((vy + sy * r) - cy, vx - cx)
        diff = a1 - a0
        while diff > math.pi:
            diff -= 2 * math.pi
        while diff < -math.pi:
            diff += 2 * math.pi
        for i in range(1, steps):
            a = a0 + diff * (i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        pts.append((vx, vy + sy * r))
        draw.polygon(pts, fill=fill)

    if tl:
        draw_fillet(x, y, 1, 1)
    if tr:
        draw_fillet(x + cell, y, -1, 1)
    if br:
        draw_fillet(x + cell, y + cell, -1, -1)
    if bl:
        draw_fillet(x, y + cell, 1, -1)


def _concave_fillet_svg(x: float, y: float, cell: float, r: float, corner: str) -> str:
    def fmt(v: float) -> str:
        return f"{v:.3f}".rstrip("0").rstrip(".") or "0"

    if corner == "tl":
        return f"M{fmt(x)},{fmt(y)}H{fmt(x + r)}A{fmt(r)},{fmt(r)} 0 0 0 {fmt(x)},{fmt(y + r)}Z"
    if corner == "tr":
        return f"M{fmt(x + cell)},{fmt(y)}H{fmt(x + cell - r)}A{fmt(r)},{fmt(r)} 0 0 1 {fmt(x + cell)},{fmt(y + r)}Z"
    if corner == "br":
        return f"M{fmt(x + cell)},{fmt(y + cell)}H{fmt(x + cell - r)}A{fmt(r)},{fmt(r)} 0 0 0 {fmt(x + cell)},{fmt(y + cell - r)}Z"
    return f"M{fmt(x)},{fmt(y + cell)}H{fmt(x + r)}A{fmt(r)},{fmt(r)} 0 0 1 {fmt(x)},{fmt(y + cell - r)}Z"


def _make_gradient_image(size: int, color1: str, color2: str, angle_deg: float) -> Image.Image:
    """Create a smooth linear gradient RGB image using a tiny canvas upscaled cleanly."""
    grad_dim = 256
    rad = math.radians(angle_deg)
    dx = math.cos(rad)
    dy = math.sin(rad)
    c1 = _hex_to_rgb(color1)
    c2 = _hex_to_rgb(color2)
    base = Image.new("RGB", (grad_dim, grad_dim))
    pixels = base.load()
    span = abs(dx) + abs(dy)
    min_proj = -0.5 * span
    for py in range(grad_dim):
        ny = (py / (grad_dim - 1)) - 0.5
        for px in range(grad_dim):
            nx = (px / (grad_dim - 1)) - 0.5
            t = (nx * dx + ny * dy - min_proj) / span
            t = max(0.0, min(1.0, t))
            pixels[px, py] = (
                round(c1[0] + (c2[0] - c1[0]) * t),
                round(c1[1] + (c2[1] - c1[1]) * t),
                round(c1[2] + (c2[2] - c1[2]) * t),
            )
    return base.resize((size, size), Image.Resampling.BILINEAR)


def _active_body_cell(matrix, n: int, x: int, y: int) -> bool:
    if x < 0 or y < 0 or x >= n or y >= n:
        return False
    if _is_finder_cell(x, y, n):
        return False
    return bool(matrix[y][x])


def _plate_excludes_cell(
    x: int,
    y: int,
    n: int,
    cell: float,
    offset: float,
    logo_active: bool,
    plate_width: float,
    plate_shape: str,
    resolution: float,
) -> bool:
    if not logo_active or plate_shape == "none":
        return False
    cx = cy = resolution / 2.0
    mx = offset + (x + 0.5) * cell
    my = offset + (y + 0.5) * cell
    half = plate_width / 2.0
    if plate_shape == "circle":
        return math.hypot(mx - cx, my - cy) < half + cell * 0.12
    return abs(mx - cx) < half + cell * 0.12 and abs(my - cy) < half + cell * 0.12


def _effective_finder_shapes(settings: dict) -> tuple[str, str, str]:
    outer = settings.get("finder_shape", "rounded")
    inner = settings.get("finder_inner_shape", outer)
    center = settings.get("finder_center_shape", outer)
    return outer, inner, center


def _finder_geometry(shape: str, box_size: float, custom_radius: int) -> float:
    return box_size * _shape_radius_ratio(shape, custom_radius)


def render_matrix(qr, settings: dict, logo=None) -> Image.Image:
    """Render a crisp, 4x supersampled antialiased QR code image."""
    matrix = qr.get_matrix()
    n = qr.modules_count
    resolution = settings["resolution"]
    margin = settings["margin"]
    transparent = bool(settings.get("transparent"))
    bg_hex = settings["background"]
    fg_hex = settings["foreground"]
    gradient_enabled = bool(settings.get("gradient_enabled"))
    fg2_hex = settings.get("gradient_color_2", fg_hex)
    gradient_angle = float(settings.get("gradient_angle", 135))
    shape = settings["module_shape"]
    roundness = int(settings["module_roundness"])
    alignment_style = settings.get("alignment_style", "default")
    align_cells = _alignment_cells(qr) if alignment_style != "default" else set()
    logo_active = logo is not None

    # Use 2x-4x supersampling depending on export size to stay fast yet ultra-crisp.
    scale = SUPERSAMPLE if resolution <= 1200 else 2
    hi_res = resolution * scale
    cell = hi_res / (n + margin * 2)
    offset = margin * cell
    logo_width, plate_width, plate_shape = _logo_metrics(n, cell, settings)

    # Render body modules onto an alpha mask so gradients & transparency compose cleanly.
    body_mask = Image.new("L", (hi_res, hi_res), 0)
    mdraw = ImageDraw.Draw(body_mask)

    for y in range(n):
        for x in range(n):
            if _is_finder_cell(x, y, n):
                continue
            if _plate_excludes_cell(x, y, n, cell, offset, logo_active, plate_width, plate_shape, hi_res):
                continue

            mx = offset + x * cell
            my = offset + y * cell
            active = bool(matrix[y][x])

            if active:
                if (x, y) in align_cells:
                    if alignment_style == "dots":
                        pad = cell * 0.06
                        mdraw.ellipse((mx + pad, my + pad, mx + cell - pad, my + cell - pad), fill=255)
                        continue
                    if alignment_style == "rounded":
                        pad = cell * 0.04
                        mdraw.rounded_rectangle(
                            (mx + pad, my + pad, mx + cell - pad, my + cell - pad),
                            radius=cell * 0.30,
                            fill=255,
                        )
                        continue

                n_on = _active_body_cell(matrix, n, x, y - 1)
                e_on = _active_body_cell(matrix, n, x + 1, y)
                s_on = _active_body_cell(matrix, n, x, y + 1)
                w_on = _active_body_cell(matrix, n, x - 1, y)

                if shape == "circle":
                    pad = cell * 0.06
                    mdraw.ellipse((mx + pad, my + pad, mx + cell - pad, my + cell - pad), fill=255)
                elif shape == "vertical-pill":
                    pad_x = cell * 0.08
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, cell - 2 * pad_x)
                    ov = cell * 0.015 if (n_on or s_on) else 0.0
                    _draw_rounded_rect_pil(
                        mdraw,
                        mx + pad_x,
                        my - (ov if n_on else 0.0),
                        cell - 2 * pad_x,
                        cell + (ov if n_on else 0.0) + (ov if s_on else 0.0),
                        rtl, rtr, rbr, rbl,
                        fill=255,
                    )
                elif shape == "horizontal-pill":
                    pad_y = cell * 0.08
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, cell - 2 * pad_y)
                    ov = cell * 0.015 if (e_on or w_on) else 0.0
                    _draw_rounded_rect_pil(
                        mdraw,
                        mx - (ov if w_on else 0.0),
                        my + pad_y,
                        cell + (ov if w_on else 0.0) + (ov if e_on else 0.0),
                        cell - 2 * pad_y,
                        rtl, rtr, rbr, rbl,
                        fill=255,
                    )
                else:
                    # square, rounded, soft (liquid), rounded-rect (classy)
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, cell)
                    overlap = max(0.75, cell * 0.015) if shape != "square" else max(0.75, cell * 0.01)
                    ox0 = overlap if w_on else 0.0
                    oy0 = overlap if n_on else 0.0
                    ox1 = overlap if e_on else 0.0
                    oy1 = overlap if s_on else 0.0
                    _draw_rounded_rect_pil(
                        mdraw,
                        mx - ox0,
                        my - oy0,
                        cell + ox0 + ox1,
                        cell + oy0 + oy1,
                        rtl, rtr, rbr, rbl,
                        fill=255,
                    )
            elif shape == "soft" and roundness >= 20 and (x, y) not in align_cells:
                # Concave liquid fillets at inner L-junctions where 2 orthogonal neighbors are ON
                # and the diagonal between them is also ON (true smooth metaball look).
                n_on = _active_body_cell(matrix, n, x, y - 1)
                e_on = _active_body_cell(matrix, n, x + 1, y)
                s_on = _active_body_cell(matrix, n, x, y + 1)
                w_on = _active_body_cell(matrix, n, x - 1, y)
                nw_on = _active_body_cell(matrix, n, x - 1, y - 1)
                ne_on = _active_body_cell(matrix, n, x + 1, y - 1)
                se_on = _active_body_cell(matrix, n, x + 1, y + 1)
                sw_on = _active_body_cell(matrix, n, x - 1, y + 1)
                fillet_r = cell * (0.14 + 0.16 * (roundness / 100.0))
                corners = (
                    n_on and w_on and nw_on,
                    n_on and e_on and ne_on,
                    s_on and e_on and se_on,
                    s_on and w_on and sw_on,
                )
                if any(corners):
                    _draw_concave_fillets_pil(mdraw, mx, my, cell, fillet_r, corners, fill=255, bg_cut=0)

    # Compose base RGBA canvas.
    if transparent:
        canvas = Image.new("RGBA", (hi_res, hi_res), (0, 0, 0, 0))
    else:
        bg_rgb = _hex_to_rgb(bg_hex)
        canvas = Image.new("RGBA", (hi_res, hi_res), (*bg_rgb, 255))

    # Paint body mask with solid colour or linear gradient.
    if gradient_enabled and fg2_hex.upper() != fg_hex.upper():
        grad = _make_gradient_image(hi_res, fg_hex, fg2_hex, gradient_angle).convert("RGBA")
        canvas.paste(grad, (0, 0), body_mask)
    else:
        fg_layer = Image.new("RGBA", (hi_res, hi_res), (*_hex_to_rgb(fg_hex), 255))
        canvas.paste(fg_layer, (0, 0), body_mask)

    # Draw finder patterns separately with exact 7:5:3 geometry and clean alpha punching.
    outer_shape, inner_shape, center_shape = _effective_finder_shapes(settings)
    finder_radius = int(settings.get("finder_radius", 30))
    use_custom_finder_colors = settings.get("finder_color_mode") == "custom"
    outer_hex = settings["finder_outer_color"] if use_custom_finder_colors else fg_hex
    center_hex = settings["finder_center_color"] if use_custom_finder_colors else fg_hex
    ring_hex = settings["finder_ring_color"] if use_custom_finder_colors else bg_hex

    # If using gradient and inheriting colors, sample finder masks through gradient layer.
    finder_outer_mask = Image.new("L", (hi_res, hi_res), 0)
    finder_ring_mask = Image.new("L", (hi_res, hi_res), 0)
    finder_center_mask = Image.new("L", (hi_res, hi_res), 0)
    f_outer_draw = ImageDraw.Draw(finder_outer_mask)
    f_ring_draw = ImageDraw.Draw(finder_ring_mask)
    f_center_draw = ImageDraw.Draw(finder_center_mask)

    for left, top in _finder_eyes(n):
        x0 = offset + left * cell
        y0 = offset + top * cell
        ow = 7 * cell
        orad = _finder_geometry(outer_shape, ow, finder_radius)
        f_outer_draw.rounded_rectangle((x0, y0, x0 + ow, y0 + ow), radius=orad, fill=255)

        rx0 = x0 + cell
        ry0 = y0 + cell
        rw = 5 * cell
        rrad = _finder_geometry(inner_shape, rw, finder_radius)
        # Punch ring out of outer frame mask for crystal-clean transparent corners.
        f_outer_draw.rounded_rectangle((rx0, ry0, rx0 + rw, ry0 + rw), radius=rrad, fill=0)
        f_ring_draw.rounded_rectangle((rx0, ry0, rx0 + rw, ry0 + rw), radius=rrad, fill=255)

        cx0 = x0 + 2 * cell
        cy0 = y0 + 2 * cell
        cw = 3 * cell
        crad = _finder_geometry(center_shape, cw, finder_radius)
        f_ring_draw.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + cw), radius=crad, fill=0)
        f_center_draw.rounded_rectangle((cx0, cy0, cx0 + cw, cy0 + cw), radius=crad, fill=255)

    # Paint ring background (only when opaque or explicitly custom colored).
    if not transparent:
        ring_layer = Image.new("RGBA", (hi_res, hi_res), (*_hex_to_rgb(ring_hex), 255))
        canvas.paste(ring_layer, (0, 0), finder_ring_mask)
    elif use_custom_finder_colors and ring_hex.upper() != bg_hex.upper():
        ring_layer = Image.new("RGBA", (hi_res, hi_res), (*_hex_to_rgb(ring_hex), 255))
        canvas.paste(ring_layer, (0, 0), finder_ring_mask)

    if gradient_enabled and not use_custom_finder_colors and fg2_hex.upper() != fg_hex.upper():
        grad = _make_gradient_image(hi_res, fg_hex, fg2_hex, gradient_angle).convert("RGBA")
        canvas.paste(grad, (0, 0), finder_outer_mask)
        canvas.paste(grad, (0, 0), finder_center_mask)
    else:
        outer_layer = Image.new("RGBA", (hi_res, hi_res), (*_hex_to_rgb(outer_hex), 255))
        center_layer = Image.new("RGBA", (hi_res, hi_res), (*_hex_to_rgb(center_hex), 255))
        canvas.paste(outer_layer, (0, 0), finder_outer_mask)
        canvas.paste(center_layer, (0, 0), finder_center_mask)

    # Optional center logo with crisp antialiased plate/cutout.
    if logo is not None:
        cx = cy = hi_res / 2.0
        half_plate = plate_width / 2.0
        plate_box = (round(cx - half_plate), round(cy - half_plate), round(cx + half_plate), round(cy + half_plate))
        if settings.get("logo_plate", True) and plate_shape != "none":
            plate_fill = (0, 0, 0, 0) if transparent else (*_hex_to_rgb(bg_hex), 255)
            pdraw = ImageDraw.Draw(canvas)
            if plate_shape == "circle":
                pdraw.ellipse(plate_box, fill=plate_fill)
            else:
                pdraw.rounded_rectangle(plate_box, radius=round(plate_width * 0.22), fill=plate_fill)
        logo_copy = logo.convert("RGBA").copy()
        logo_px = max(1, round(logo_width))
        scale_factor = logo_px / max(logo_copy.width, logo_copy.height)
        target_w = max(1, round(logo_copy.width * scale_factor))
        target_h = max(1, round(logo_copy.height * scale_factor))
        logo_copy = logo_copy.resize((target_w, target_h), Image.Resampling.LANCZOS)
        paste_pos = (round(cx - logo_copy.width / 2.0), round(cy - logo_copy.height / 2.0))
        canvas.alpha_composite(logo_copy, paste_pos)

    # Downsample to exact target resolution with LANCZOS for silky-smooth edges.
    final = canvas.resize((resolution, resolution), Image.Resampling.LANCZOS)
    return final if transparent else final.convert("RGB")


def render_svg(qr, settings: dict, logo_data_uri: str | None = None) -> str:
    """Render an infinitely scalable vector SVG using the exact same geometry rules."""
    matrix = qr.get_matrix()
    n = qr.modules_count
    resolution = settings["resolution"]
    margin = settings["margin"]
    transparent = bool(settings.get("transparent"))
    bg_hex = settings["background"]
    fg_hex = settings["foreground"]
    gradient_enabled = bool(settings.get("gradient_enabled"))
    fg2_hex = settings.get("gradient_color_2", fg_hex)
    gradient_angle = float(settings.get("gradient_angle", 135))
    shape = settings["module_shape"]
    roundness = int(settings["module_roundness"])
    alignment_style = settings.get("alignment_style", "default")
    align_cells = _alignment_cells(qr) if alignment_style != "default" else set()
    logo_active = bool(logo_data_uri)

    view = float(n + margin * 2)
    cell = 1.0
    offset = float(margin)
    logo_width, plate_width, plate_shape = _logo_metrics(n, cell, settings)

    def fmt(v: float) -> str:
        return f"{v:.3f}".rstrip("0").rstrip(".") or "0"

    defs: list[str] = []
    use_grad = gradient_enabled and fg2_hex.upper() != fg_hex.upper()
    if use_grad:
        rad = math.radians(gradient_angle)
        x1 = 0.5 - 0.5 * math.cos(rad)
        y1 = 0.5 - 0.5 * math.sin(rad)
        x2 = 0.5 + 0.5 * math.cos(rad)
        y2 = 0.5 + 0.5 * math.sin(rad)
        defs.append(
            f'<linearGradient id="qr-grad" gradientUnits="userSpaceOnUse" '
            f'x1="{fmt(x1 * view)}" y1="{fmt(y1 * view)}" x2="{fmt(x2 * view)}" y2="{fmt(y2 * view)}">'
            f'<stop offset="0%" stop-color="{xml_escape(fg_hex)}"/>'
            f'<stop offset="100%" stop-color="{xml_escape(fg2_hex)}"/></linearGradient>'
        )

    body_fill = "url(#qr-grad)" if use_grad else xml_escape(fg_hex)
    use_custom_finder_colors = settings.get("finder_color_mode") == "custom"
    outer_fill = xml_escape(settings["finder_outer_color"]) if use_custom_finder_colors else body_fill
    center_fill = xml_escape(settings["finder_center_color"]) if use_custom_finder_colors else body_fill
    ring_fill = xml_escape(settings["finder_ring_color"]) if use_custom_finder_colors else xml_escape(bg_hex)

    paths: list[str] = []
    circles: list[str] = []

    for y in range(n):
        for x in range(n):
            if _is_finder_cell(x, y, n):
                continue
            if _plate_excludes_cell(x, y, n, cell, offset, logo_active, plate_width, plate_shape, view):
                continue
            mx = offset + x
            my = offset + y
            if matrix[y][x]:
                if (x, y) in align_cells:
                    if alignment_style == "dots":
                        circles.append(f'<circle cx="{fmt(mx + 0.5)}" cy="{fmt(my + 0.5)}" r="0.44"/>')
                        continue
                    if alignment_style == "rounded":
                        paths.append(_rounded_rect_svg_path(mx + 0.04, my + 0.04, 0.92, 0.92, 0.3, 0.3, 0.3, 0.3))
                        continue

                n_on = _active_body_cell(matrix, n, x, y - 1)
                e_on = _active_body_cell(matrix, n, x + 1, y)
                s_on = _active_body_cell(matrix, n, x, y + 1)
                w_on = _active_body_cell(matrix, n, x - 1, y)

                if shape == "circle":
                    circles.append(f'<circle cx="{fmt(mx + 0.5)}" cy="{fmt(my + 0.5)}" r="0.44"/>')
                elif shape == "vertical-pill":
                    pad_x = 0.08
                    w_box = 1.0 - 2 * pad_x
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, w_box)
                    ov = 0.02 if (n_on or s_on) else 0.0
                    paths.append(
                        _rounded_rect_svg_path(
                            mx + pad_x,
                            my - (ov if n_on else 0.0),
                            w_box,
                            1.0 + (ov if n_on else 0.0) + (ov if s_on else 0.0),
                            rtl, rtr, rbr, rbl,
                        )
                    )
                elif shape == "horizontal-pill":
                    pad_y = 0.08
                    h_box = 1.0 - 2 * pad_y
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, h_box)
                    ov = 0.02 if (e_on or w_on) else 0.0
                    paths.append(
                        _rounded_rect_svg_path(
                            mx - (ov if w_on else 0.0),
                            my + pad_y,
                            1.0 + (ov if w_on else 0.0) + (ov if e_on else 0.0),
                            h_box,
                            rtl, rtr, rbr, rbl,
                        )
                    )
                else:
                    rtl, rtr, rbr, rbl = _module_corner_radii(shape, roundness, n_on, e_on, s_on, w_on, 1.0)
                    ox0 = 0.015 if w_on else 0.0
                    oy0 = 0.015 if n_on else 0.0
                    ox1 = 0.015 if e_on else 0.0
                    oy1 = 0.015 if s_on else 0.0
                    paths.append(
                        _rounded_rect_svg_path(
                            mx - ox0, my - oy0, 1.0 + ox0 + ox1, 1.0 + oy0 + oy1, rtl, rtr, rbr, rbl
                        )
                    )
            elif shape == "soft" and roundness >= 20 and (x, y) not in align_cells:
                n_on = _active_body_cell(matrix, n, x, y - 1)
                e_on = _active_body_cell(matrix, n, x + 1, y)
                s_on = _active_body_cell(matrix, n, x, y + 1)
                w_on = _active_body_cell(matrix, n, x - 1, y)
                fillet_r = 0.14 + 0.16 * (roundness / 100.0)
                if n_on and w_on and _active_body_cell(matrix, n, x - 1, y - 1):
                    paths.append(_concave_fillet_svg(mx, my, 1.0, fillet_r, "tl"))
                if n_on and e_on and _active_body_cell(matrix, n, x + 1, y - 1):
                    paths.append(_concave_fillet_svg(mx, my, 1.0, fillet_r, "tr"))
                if s_on and e_on and _active_body_cell(matrix, n, x + 1, y + 1):
                    paths.append(_concave_fillet_svg(mx, my, 1.0, fillet_r, "br"))
                if s_on and w_on and _active_body_cell(matrix, n, x - 1, y + 1):
                    paths.append(_concave_fillet_svg(mx, my, 1.0, fillet_r, "bl"))

    outer_shape, inner_shape, center_shape = _effective_finder_shapes(settings)
    finder_radius = int(settings.get("finder_radius", 30))
    finder_outer_paths: list[str] = []
    finder_ring_paths: list[str] = []
    finder_center_paths: list[str] = []

    for left, top in _finder_eyes(n):
        x0 = offset + left
        y0 = offset + top
        orad = _finder_geometry(outer_shape, 7.0, finder_radius)
        rrad = _finder_geometry(inner_shape, 5.0, finder_radius)
        crad = _finder_geometry(center_shape, 3.0, finder_radius)
        outer_p = _rounded_rect_svg_path(x0, y0, 7.0, 7.0, orad, orad, orad, orad)
        ring_p = _rounded_rect_svg_path(x0 + 1.0, y0 + 1.0, 5.0, 5.0, rrad, rrad, rrad, rrad)
        center_p = _rounded_rect_svg_path(x0 + 2.0, y0 + 2.0, 3.0, 3.0, crad, crad, crad, crad)
        finder_outer_paths.append(f"{outer_p} {ring_p}")
        finder_ring_paths.append(f"{ring_p} {center_p}")
        finder_center_paths.append(center_p)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{resolution}" height="{resolution}" viewBox="0 0 {fmt(view)} {fmt(view)}">',
    ]
    if defs:
        svg.append(f"<defs>{''.join(defs)}</defs>")
    if not transparent:
        svg.append(f'<rect width="{fmt(view)}" height="{fmt(view)}" fill="{xml_escape(bg_hex)}"/>')

    body_group_parts = []
    if paths:
        body_group_parts.append(f'<path d="{" ".join(paths)}"/>')
    if circles:
        body_group_parts.append("".join(circles))
    if body_group_parts:
        svg.append(f'<g fill="{body_fill}">{"".join(body_group_parts)}</g>')

    if (not transparent) or (use_custom_finder_colors and settings["finder_ring_color"].upper() != bg_hex.upper()):
        svg.append(f'<path fill-rule="evenodd" fill="{ring_fill}" d="{" ".join(finder_ring_paths)}"/>')
    svg.append(f'<path fill-rule="evenodd" fill="{outer_fill}" d="{" ".join(finder_outer_paths)}"/>')
    svg.append(f'<path fill="{center_fill}" d="{" ".join(finder_center_paths)}"/>')

    if logo_data_uri:
        center = view / 2.0
        half_plate = plate_width / 2.0
        if settings.get("logo_plate", True) and plate_shape != "none" and not transparent:
            if plate_shape == "circle":
                svg.append(
                    f'<circle cx="{fmt(center)}" cy="{fmt(center)}" r="{fmt(half_plate)}" fill="{xml_escape(bg_hex)}"/>'
                )
            else:
                rad = plate_width * 0.22
                svg.append(
                    f'<rect x="{fmt(center - half_plate)}" y="{fmt(center - half_plate)}" '
                    f'width="{fmt(plate_width)}" height="{fmt(plate_width)}" rx="{fmt(rad)}" fill="{xml_escape(bg_hex)}"/>'
                )
        half_logo = logo_width / 2.0
        svg.append(
            f'<image href="{xml_escape(logo_data_uri)}" x="{fmt(center - half_logo)}" y="{fmt(center - half_logo)}" '
            f'width="{fmt(logo_width)}" height="{fmt(logo_width)}" preserveAspectRatio="xMidYMid meet"/>'
        )
    svg.append("</svg>")
    return "\n".join(svg)
