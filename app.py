from __future__ import annotations

import base64
from io import BytesIO
import os

from flask import Flask, Response, jsonify, render_template, request, send_file
from PIL import Image, UnidentifiedImageError

from qr.generator import build_qr_meta, build_qr_svg
from qr.validation import DESIGN_PRESETS, PALETTES, validate_request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024


def _read_logo(files, enabled: bool):
    logo_file = files.get("logo") if enabled else None
    if not logo_file or not logo_file.filename:
        return None, None
    raw = logo_file.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Logo files must be 2 MB or smaller.")
    try:
        source = Image.open(BytesIO(raw))
        fmt = source.format
        if fmt not in ("PNG", "JPEG", "WEBP"):
            raise ValueError("Choose a PNG, JPG, or WebP logo.")
        if source.width > 2000 or source.height > 2000:
            raise ValueError("Logo dimensions must be 2000 × 2000 pixels or smaller.")
        logo = source.convert("RGBA")
        mime = "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"
        data_uri = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
        return logo, data_uri
    except (UnidentifiedImageError, OSError):
        raise ValueError("Choose a valid PNG, JPG, or WebP logo.") from None


def generate_from_form(form, files):
    data, settings, warnings = validate_request(form)
    logo, logo_data_uri = _read_logo(files, settings["logo_enabled"])
    image, scan_status, decoded, scan_message, meta, qr = build_qr_meta(data, settings, logo)
    return data, settings, image, scan_status, decoded, warnings, scan_message, meta, qr, logo_data_uri


@app.get("/")
def index():
    return render_template("index.html", presets=DESIGN_PRESETS, palettes=PALETTES)


@app.post("/api/generate")
def generate():
    try:
        download_mode = request.form.get("download", "")
        data, settings, warnings = validate_request(request.form)
        logo, logo_uri = _read_logo(request.files, settings["logo_enabled"])
        render_settings = settings
        if download_mode not in ("1", "svg") and settings["resolution"] > 600:
            # Cap live preview rasterization at 600px for fast, low-memory cloud previews.
            render_settings = {**settings, "resolution": 600}
        image, status, decoded, scan_message, meta, qr = build_qr_meta(data, render_settings, logo)
        can_download = status == "Not tested" or decoded == data

        if download_mode in ("1", "svg"):
            if not can_download:
                return jsonify(
                    error="This design did not pass the local scan check. Adjust the shape or contrast before downloading.",
                    status="Needs attention",
                    can_download=False,
                ), 422
            if download_mode == "svg":
                svg_markup = build_qr_svg(data, settings, logo_uri, qr=qr)
                return Response(
                    svg_markup,
                    mimetype="image/svg+xml",
                    headers={"Content-Disposition": 'attachment; filename="qr-code.svg"'},
                )
            output = BytesIO()
            image.save(output, format="PNG", optimize=True)
            output.seek(0)
            return send_file(
                output, mimetype="image/png", as_attachment=True, download_name="qr-code.png"
            )

        output = BytesIO()
        image.save(output, format="PNG", optimize=True)
        encoded = base64.b64encode(output.getvalue()).decode("ascii")
        return jsonify(
            image=f"data:image/png;base64,{encoded}",
            status=status,
            decoded=decoded,
            scan_message=scan_message,
            warnings=warnings,
            settings=settings,
            meta=meta,
            can_download=can_download,
        )
    except ValueError as exc:
        return jsonify(error=str(exc), status="Needs attention", warnings=[]), 400
    except Exception:
        app.logger.exception("QR generation failed")
        return jsonify(error="QR generation failed. Check the settings and try again."), 500


@app.errorhandler(413)
def too_large(_error):
    if request.path.startswith("/api/"):
        return jsonify(error="The upload is too large. Logo files must be 2 MB or smaller."), 413
    return "Upload too large", 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
