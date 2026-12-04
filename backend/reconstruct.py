"""Experimental fixed-viewport reconstruction, using OCR and contour heuristics."""
import argparse
import html
import io
import json
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from app.baseline import inspect_image
from app.ocr import get_engine
from app.shapes import detect_shapes
from app.typography import text_style
from react_export import write_react_project


def color(pixels):
    values, counts = np.unique(pixels.reshape(-1, 3), axis=0, return_counts=True)
    return "#" + "".join(f"{int(v):02x}" for v in values[counts.argmax()])


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i+2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contains(parent, child):
    return (parent["x"] <= child["x"] and parent["y"] <= child["y"]
            and parent["x"] + parent["width"] >= child["x"] + child["width"]
            and parent["y"] + parent["height"] >= child["y"] + child["height"])


def classify(box, labels):
    """Name a detected box and say how sure the heuristic is (0-1).

    Anything without clear evidence becomes a plain box instead of an input,
    so badges, dividers and icon buttons are no longer exported as <input>.
    """
    x, y, w, h = (box[k] for k in ("x", "y", "width", "height"))
    if "src" in box:
        return "image", 0.7
    if box.get("nested") or h > 100:
        return "container", 0.85
    if len(labels) == 1:
        label = labels[0][1]
        centre = abs(label["x"] + label["width"] / 2 - (x + w / 2))
        if centre < w * .18:
            return "button", 0.9
        left_aligned = label["x"] - x < w * .25
        light = luminance(box.get("background", "#ffffff")) > 0.6
        if left_aligned and light and w >= 2.5 * h:
            return "input", 0.65
        # A single off-centre label on a filled shape: probably an icon + label button.
        return "button", 0.55
    if not labels and w >= 3 * h and h <= 80 and luminance(box.get("background", "#ffffff")) > 0.6 \
            and box.get("border", box.get("background")) != box.get("background"):
        return "input", 0.6
    return "container", 0.5


def clamp_box(item, width, height):
    """Keep OCR and contour boxes inside the screenshot so /render accepts them."""
    x = min(max(0, int(item["x"])), width - 1)
    y = min(max(0, int(item["y"])), height - 1)
    item.update(x=x, y=y,
                width=max(1, min(int(item["width"]), width - x)),
                height=max(1, min(int(item["height"]), height - y)))
    return item


def reconstruct(payload):
    inspect_image(payload)  # Enforce the existing image safety limits.
    rgb = np.asarray(Image.open(io.BytesIO(payload)).convert("RGB"))
    height, width = rgb.shape[:2]
    # One cached engine per process; RapidOCR maps boxes back to source pixels.
    engine = get_engine(RapidOCR)
    found, _ = engine(payload, use_cls=False)
    texts = []
    for polygon, value, confidence in found or []:
        points = np.array(polygon)
        x, y = points.min(axis=0)
        right, bottom = points.max(axis=0)
        text = clamp_box({"x": x, "y": y, "width": right - x, "height": bottom - y}, width, height)
        texts.append({**text, "text": value, "confidence": float(confidence)})
    boxes = [clamp_box(b, width, height) for b in detect_shapes(rgb, texts)]
    elements = []
    consumed = {i for i, t in enumerate(texts) if any('src' in b and contains(b, t) for b in boxes)}
    for i, text in enumerate(texts):
        if i not in consumed:
            text.update(text_style(rgb, text))
    for box in boxes:
        box["nested"] = any(contains(box, other) and other is not box and "src" not in other for other in boxes)
    for index, box in enumerate(boxes):
        labels = [(i, t) for i, t in enumerate(texts) if i not in consumed and contains(box, t)]
        kind, certainty = classify(box, labels)
        element = {k: v for k, v in box.items() if k not in ("nested", "shape_score")}
        element.update(id=f"element-{index}", type=kind,
                       confidence=round(min(certainty, box.get("shape_score", 1.0)), 3))
        if kind in {"button", "image"}:
            element["text"] = " ".join(t["text"] for _, t in labels)
            consumed.update(i for i, _ in labels)
        if kind == "button" and labels:
            element.update({key: labels[0][1][key] for key in ("color", "font_size", "font_weight", "font_family") if key in labels[0][1]})
        if kind == "input" and labels:
            # The text inside an input is its placeholder, not a separate layer on top of it.
            label = labels[0][1]
            element["placeholder"] = label["text"]
            element.update({key: label[key] for key in ("color", "font_size", "font_family") if key in label})
            consumed.add(labels[0][0])
        parents = [e for e in elements if e["type"] == "container" and contains(e, box)]
        element["parent_id"] = min(parents, key=lambda e: e["width"]*e["height"])["id"] if parents else None
        elements.append(element)
    for i, text in enumerate(texts):
        if i in consumed:
            continue
        parents = [e for e in elements if e["type"] == "container" and contains(e, text)]
        elements.append({**text, "id": f"text-{i}", "type": "text",
                         "confidence": round(text["confidence"], 3),
                         "parent_id": min(parents, key=lambda e: e["width"]*e["height"])["id"] if parents else None})
    # Sample every 4th pixel: the most common colour is the same and far cheaper than all 4 MP.
    return {"version": 1, "viewport": {"width": width, "height": height}, "background": color(rgb[::4, ::4]), "elements": elements, "limitations": ["Heuristic labels, not a trained UI detector", "Fixed viewport; no responsive inference", "Fonts, borders, and corner radii are estimates", "Detected photos and graphics are embedded image crops, not editable vectors; large assets may be downscaled", "No working authentication"]}


def export(layout):
    rules = ["*{box-sizing:border-box}", f"body{{margin:0;background:{layout['background']};font-family:Arial,sans-serif}}", f".page{{position:relative;width:{layout['viewport']['width']}px;height:{layout['viewport']['height']}px}}"]
    markup = []
    for e in layout["elements"]:
        identity = e["id"]
        font = {'sans-serif':'Arial,sans-serif', 'serif':'"Times New Roman",serif', 'monospace':'"Courier New",monospace'}.get(e.get('font_family'), 'Arial,sans-serif')
        rules.append(f"#{identity}{{position:absolute;left:{e['x']}px;top:{e['y']}px;width:{e['width']}px;height:{e['height']}px;}}")
        if e["type"] == "image":
            markup.append(f'<img id="{identity}" src="{html.escape(e["src"], quote=True)}" alt="Reconstructed graphic">')
        elif e["type"] == "text":
            rules.append(f"#{identity}{{font-family:{font};font-size:{e.get('font_size', round(e['height']*0.95))}px;line-height:{e.get('line_height', 1)};font-weight:{e.get('font_weight', 400)};text-align:{e.get('text_align', 'left')};white-space:{'pre-wrap' if e.get('wrap') else 'nowrap'};overflow-wrap:{'anywhere' if e.get('wrap') else 'normal'};color:{e.get('color', '#172554')}}}")
            markup.append(f'<div id="{identity}">{html.escape(e["text"])}</div>')
        else:
            radius = "50%" if e.get("geometry") == "ellipse" else f"{e['radius']}px"
            rules.append(f"#{identity}{{background:{e['background']};border:{e.get('border_width', 1)}px solid {e['border']};border-radius:{radius};padding:0}}")
            if e["type"] == "button":
                rules.append(f"#{identity}{{color:{e.get('color', '#ffffff')};font:{e.get('font_size', 20)}px {font};font-weight:{e.get('font_weight', 400)};line-height:{e.get('line_height', 'normal')};text-align:{e.get('text_align', 'center')};white-space:{'pre-wrap' if e.get('wrap') else 'normal'}}}")
                markup.append(f'<button type="button" id="{identity}">{html.escape(e.get("text", ""))}</button>')
            elif e["type"] == "input":
                placeholder = e.get("placeholder")
                rules.append(f"#{identity}{{font:{e.get('font_size', 16)}px {font};color:{e.get('color', '#172554')};padding:0 12px}}")
                if placeholder:
                    rules.append(f"#{identity}::placeholder{{color:{e.get('color', '#64748b')};opacity:1}}")
                    markup.append(f'<input id="{identity}" placeholder="{html.escape(placeholder, quote=True)}" aria-label="{html.escape(placeholder, quote=True)}" autocomplete="off">')
                else:
                    markup.append(f'<input id="{identity}" aria-label="Input" autocomplete="off">')
            else:
                markup.append(f'<div id="{identity}" aria-hidden="true"></div>')
    from app.responsive import wrap_markup, responsive_css
    markup = wrap_markup(layout, markup)
    rules.append(responsive_css(layout))
    document = '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ScreenWeave reconstruction</title><link rel="stylesheet" href="styles.css"></head><body><main class="page">' + "\n".join(markup) + '</main></body></html>'
    return document, "\n".join(rules)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("reports/reconstruction/login"))
    args = parser.parse_args()
    start = time.perf_counter()
    layout = reconstruct(args.input.read_bytes())
    document, css = export(layout)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "layout.json").write_text(json.dumps(layout, indent=2), encoding="utf-8")
    (args.output / "index.html").write_text(document, encoding="utf-8")
    (args.output / "styles.css").write_text(css, encoding="utf-8")
    write_react_project(layout, css, args.output / "react")
    print(json.dumps({"seconds": round(time.perf_counter()-start, 3), "elements": [{"type": e["type"], "text": e.get("text")} for e in layout["elements"]]}))
