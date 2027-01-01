# QR Studio

A local Flask app for creating styled QR codes for any link or text. It generates the QR matrix on your machine, renders antialiased 4x-supersampled PNG and vector SVG outputs using neighbor-aware module geometry (inspired by `qr-code-styling` and `python-qrcode`), and verifies each preview and export with an independent ZXing-C++ decode check.

## Features

- **7 Module Patterns**: `Liquid`, `Rounded`, `Square`, `Dots`, `Classy`, `V-Bars`, and `H-Bars`, with live **Corner roundness** control (`0–100%`) and **Alignment mark** styling (`Match body`, `Rounded`, `Dots`).
- **Flexible Corner Markers**: Sync all three 7×7 finder patterns together or customize outer frame, inner ring, center dot, custom radius, and colors independently.
- **Colors & Gradients**: Linked HEX/RGB/color pickers, quick swatches, **Transparent background** with checkerboard preview, optional **Linear gradient** with angle control, and a live **WCAG contrast meter** with 1-click **Darken to pass**.
- **Center Logo Support**: Drag-and-drop PNG, JPG, or WebP upload (max 2 MB) with adjustable size (`8–24%`), cutout plate (`Rounded square`, `Circle`, `None`), and automatic **High (30%)** error correction.
- **Local Verification & Export**: Live ZXing-C++ decode check on every render, **Download PNG** (`512–2000 px`), vector **Download SVG**, and **Copy PNG** to clipboard.

## Quick Start

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** in your browser. If port `5000` is in use, set `PORT=5001` before starting `app.py`.

## Studio Controls

- **Content**: Switch between **URL** and **Text** mode, or click **Try demo link**.
- **Presets**: One-click style cards (`Studio Rose`, `Berry Fade`, `Minimal Rounded`, `Soft Dots`, `Classy Leaf`, `Vertical Flow`, `Classic Mono`, `Midnight`).
- **Style / Corners / Colors / Logo / Export**: Organized into a two-column studio with a sticky live preview on the right.

## Tests

Run all automated matrix, rendering, contrast, SVG, logo, and independent ZXing decode checks:

```powershell
py -m unittest discover -s tests -v
```
