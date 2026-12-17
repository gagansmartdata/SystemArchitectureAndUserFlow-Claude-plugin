#!/usr/bin/env python3
"""Build a one-sheet diagram + point-by-point document (HTML and PDF) from a JSON spec.

Usage:
    python3 build_doc.py spec.json --out "Project - System Architecture.pdf" [--png preview.png]

Spec "type" is "architecture" or "journey". See the skill reference files for the schema.
The script prints warnings for problems it can detect (unknown ids, missing step text).
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

W = 1000  # diagram viewBox width

PALETTE = {
    "orange": {"dark": "#B5651D", "bg": "#FDF4E3", "line": "#D9A25F"},
    "blue":   {"dark": "#1F3F8F", "bg": "#EAF1FB", "line": "#7E9BD1"},
    "purple": {"dark": "#6B3FA0", "bg": "#F5EEFB", "line": "#B197D6"},
    "grey":   {"dark": "#5B6472", "bg": "#F4F5F7", "line": "#A6ADB8"},
    "green":  {"dark": "#2F7D4F", "bg": "#EAF6EE", "line": "#86BF9C"},
    "teal":   {"dark": "#0F6F7A", "bg": "#E6F4F5", "line": "#79B7BE"},
    "red":    {"dark": "#A63A3A", "bg": "#FBECEC", "line": "#D69696"},
}
DEFAULT_COLORS = ["orange", "blue", "purple", "green", "teal", "red"]
INK = "#1B2333"
MUTED = "#5F6B7D"
SANS = "'Helvetica Neue', Helvetica, Arial, 'Liberation Sans', sans-serif"
MONO = "'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', 'Courier New', monospace"

WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)


# ---------------------------------------------------------------- text helpers
def esc(s):
    return html.escape(str(s), quote=True)


def inline_md(s):
    """Escape HTML, then turn **bold** into <strong>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(s))


def text_w(s, size, bold=False):
    w = 0.0
    for ch in str(s):
        if ch == " ":
            w += 0.28
        elif ch in "iltfjI.,:;'|!()[]/":
            w += 0.30
        elif ch in "mwMW@":
            w += 0.86
        elif ch.isupper():
            w += 0.68
        elif ch.isdigit():
            w += 0.56
        else:
            w += 0.53
    return w * size * (1.07 if bold else 1.0)


def wrap(s, size, max_w, bold=False):
    words = str(s).split()
    lines, cur = [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if cur and text_w(trial, size, bold) > max_w:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines or [""]


def svg_text(x, y, s, size, fill=INK, bold=False, mono=False, anchor="start", spacing=0, italic=False):
    fam = MONO if mono else SANS
    extra = ""
    if bold:
        extra += ' font-weight="700"'
    if italic:
        extra += ' font-style="italic"'
    if spacing:
        extra += f' letter-spacing="{spacing}"'
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}"{extra}>{esc(s)}</text>')


# ---------------------------------------------------------------- icons (24x24)
def icon_svg(name, x, y, size, color):
    s = size / 24.0
    c = color
    shapes = {
        "monitor": f'<rect x="2" y="3" width="20" height="13" rx="2" fill="{c}"/><rect x="10" y="16" width="4" height="3" fill="{c}"/><rect x="6" y="19" width="12" height="2" rx="1" fill="{c}"/>',
        "laptop": f'<rect x="4" y="4" width="16" height="11" rx="1.5" fill="{c}"/><path d="M1 17h22v1.2a1.8 1.8 0 0 1-1.8 1.8H2.8A1.8 1.8 0 0 1 1 18.2z" fill="{c}"/>',
        "phone": f'<rect x="7" y="1" width="10" height="22" rx="2.2" fill="{c}"/><circle cx="12" cy="19.6" r="1.1" fill="#fff"/>',
        "lock": f'<path d="M7.5 11V7.5a4.5 4.5 0 0 1 9 0V11" fill="none" stroke="{c}" stroke-width="2.4"/><rect x="4" y="10" width="16" height="12" rx="2" fill="{c}"/>',
        "database": f'<ellipse cx="12" cy="5" rx="8" ry="3" fill="{c}"/><path d="M4 7.6v3.6c0 1.66 3.58 3 8 3s8-1.34 8-3V7.6c0 1.66-3.58 3-8 3s-8-1.34-8-3z" fill="{c}"/><path d="M4 13.6v3.6c0 1.66 3.58 3 8 3s8-1.34 8-3v-3.6c0 1.66-3.58 3-8 3s-8-1.34-8-3z" fill="{c}"/>',
        "gear": f'<circle cx="12" cy="12" r="8" fill="none" stroke="{c}" stroke-width="4" stroke-dasharray="3.3 2.98"/><circle cx="12" cy="12" r="6.2" fill="{c}"/><circle cx="12" cy="12" r="2.4" fill="#fff"/>',
        "shield": f'<path d="M12 2l8 3v6c0 5.2-3.4 9.3-8 11-4.6-1.7-8-5.8-8-11V5z" fill="{c}"/>',
        "chip": f'<rect x="6" y="6" width="12" height="12" rx="1.5" fill="{c}"/>' + "".join(
            f'<rect x="{px}" y="2" width="1.6" height="3" fill="{c}"/><rect x="{px}" y="19" width="1.6" height="3" fill="{c}"/>'
            f'<rect x="2" y="{px}" width="3" height="1.6" fill="{c}"/><rect x="19" y="{px}" width="3" height="1.6" fill="{c}"/>'
            for px in (8, 11.2, 14.4)),
        "cloud": f'<path d="M7 19a5 5 0 0 1-.6-9.96A6.5 6.5 0 0 1 19 10.5 4.25 4.25 0 0 1 18.5 19z" fill="{c}"/>',
        "user": f'<circle cx="12" cy="8" r="4.2" fill="{c}"/><path d="M4 21.5c0-4.4 3.6-7.2 8-7.2s8 2.8 8 7.2z" fill="{c}"/>',
        "users": f'<circle cx="8.5" cy="8.5" r="3.6" fill="{c}"/><path d="M1.5 20.5c0-3.8 3.1-6.2 7-6.2s7 2.4 7 6.2z" fill="{c}"/><circle cx="17" cy="7.5" r="2.9" fill="{c}"/><path d="M16.6 13.2c3.4 0 5.9 2 5.9 5.3h-5.3c-.2-2-.9-3.7-2.4-4.9.6-.3 1.2-.4 1.8-.4z" fill="{c}"/>',
        "server": f'<rect x="3" y="3.5" width="18" height="7.5" rx="1.6" fill="{c}"/><rect x="3" y="13" width="18" height="7.5" rx="1.6" fill="{c}"/><circle cx="7" cy="7.2" r="1.1" fill="#fff"/><circle cx="7" cy="16.8" r="1.1" fill="#fff"/>',
        "file": f'<path d="M6 2h8l5 5v15H6z" fill="{c}"/><path d="M14 2v5h5" fill="none" stroke="#fff" stroke-width="1.2"/>',
        "globe": f'<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="2"/><ellipse cx="12" cy="12" rx="4" ry="9" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M3 12h18" stroke="{c}" stroke-width="1.6"/>',
        "card": f'<rect x="2" y="5" width="20" height="14" rx="2" fill="{c}"/><rect x="2" y="8.5" width="20" height="2.6" fill="#fff"/>',
        "mail": f'<rect x="2" y="5" width="20" height="14" rx="2" fill="{c}"/><path d="M3.5 7l8.5 6.5L20.5 7" fill="none" stroke="#fff" stroke-width="1.6"/>',
        "chat": f'<path d="M3 4h18v12H10.5L6 20v-4H3z" fill="{c}"/>',
        "search": f'<circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="{c}" stroke-width="2.6"/><path d="M15.5 15.5L21 21" stroke="{c}" stroke-width="3" stroke-linecap="round"/>',
        "check": f'<circle cx="12" cy="12" r="10" fill="{c}"/><path d="M7 12.4l3.4 3.4L17.2 9" fill="none" stroke="#fff" stroke-width="2.4"/>',
        "calendar": f'<rect x="3" y="5" width="18" height="16" rx="2" fill="{c}"/><rect x="3" y="9.2" width="18" height="1.6" fill="#fff"/><rect x="7" y="2.5" width="2.2" height="5" rx="1" fill="{c}"/><rect x="14.8" y="2.5" width="2.2" height="5" rx="1" fill="{c}"/>',
        "mic": f'<rect x="8.5" y="2" width="7" height="12" rx="3.5" fill="{c}"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V22" fill="none" stroke="{c}" stroke-width="2"/>',
        "bell": f'<path d="M12 2.5a6.5 6.5 0 0 0-6.5 6.5v4.5L3.5 17v1.5h17V17l-2-3.5V9A6.5 6.5 0 0 0 12 2.5z" fill="{c}"/><circle cx="12" cy="20.6" r="1.9" fill="{c}"/>',
        "chart": f'<rect x="3" y="12" width="4.5" height="9" fill="{c}"/><rect x="9.75" y="6" width="4.5" height="15" fill="{c}"/><rect x="16.5" y="9.5" width="4.5" height="11.5" fill="{c}"/>',
        "bolt": f'<path d="M13.5 1.5L4 13.5h6.5L9.5 22.5 20 10h-6.8z" fill="{c}"/>',
        "key": f'<circle cx="7.5" cy="12" r="5" fill="none" stroke="{c}" stroke-width="2.8"/><path d="M12.5 12H22M18 12v4M21 12v3" stroke="{c}" stroke-width="2.6" fill="none"/>',
        "box": f'<path d="M12 2l9 4.5v11L12 22l-9-4.5v-11z" fill="{c}"/><path d="M3.6 6.8L12 11l8.4-4.2M12 11v10.5" stroke="#fff" stroke-width="1.2" fill="none"/>',
        "robot": f'<rect x="4" y="8" width="16" height="12" rx="2.5" fill="{c}"/><rect x="11" y="3" width="2" height="5" fill="{c}"/><circle cx="12" cy="3" r="1.8" fill="{c}"/><circle cx="9" cy="13.2" r="1.7" fill="#fff"/><circle cx="15" cy="13.2" r="1.7" fill="#fff"/><rect x="9" y="16.6" width="6" height="1.4" fill="#fff"/>',
    }
    if name not in shapes:
        warn(f'Unknown icon "{name}". Valid icons: {", ".join(sorted(shapes))}')
        return ""
    return f'<g transform="translate({x:.1f},{y:.1f}) scale({s:.3f})">{shapes[name]}</g>'


ICON_NAMES = ["monitor", "laptop", "phone", "lock", "database", "gear", "shield", "chip", "cloud", "user",
              "users", "server", "file", "globe", "card", "mail", "chat", "search", "check", "calendar",
              "mic", "bell", "chart", "bolt", "key", "box", "robot"]


# ---------------------------------------------------------------- node boxes
T_TITLE, T_SMALL = 9.4, 8.0
LH_TITLE, LH_SMALL = 11.5, 10.2


def measure_node(node, w):
    """Compute wrapped text + height for a node of width w. Stores layout in node['_l']."""
    has_icon = bool(node.get("icon"))
    off = 30 if has_icon else 10
    tw = w - off - 8
    title = wrap(str(node.get("title", "")).upper(), T_TITLE, tw, bold=True)
    tech = wrap(node["tech"], T_SMALL, tw) if node.get("tech") else []
    lines = []
    for ln in node.get("lines", []):
        lines.extend(wrap(ln, T_SMALL, tw))
    items = node.get("items", [])
    h = 9 + len(title) * LH_TITLE + len(tech) * LH_SMALL + len(lines) * LH_SMALL + len(items) * LH_SMALL + 6
    if has_icon:
        h = max(h, 38)
    node["_l"] = {"off": off, "title": title, "tech": tech, "lines": lines, "items": items}
    return h


def draw_node(node, pal):
    x, y, w, h = node["_x"], node["_y"], node["_w"], node["_h"]
    l = node["_l"]
    dashed = node.get("style") == "note"
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="#fff" '
           f'stroke="{pal["dark"]}" stroke-width="{0.8 if dashed else 1.1}"'
           + (' stroke-dasharray="3 2.5"' if dashed else "") + "/>"]
    if node.get("icon"):
        out.append(icon_svg(node["icon"], x + 7, y + 9, 18, pal["dark"]))
    tx = x + l["off"]
    ty = y + 9 + 8
    for t in l["title"]:
        out.append(svg_text(tx, ty, t, T_TITLE, INK, bold=True))
        ty += LH_TITLE
    ty -= 1.0
    for t in l["tech"]:
        out.append(svg_text(tx, ty, t, T_SMALL, pal["dark"]))
        ty += LH_SMALL
    for t in l["lines"]:
        out.append(svg_text(tx, ty, t, T_SMALL, MUTED))
        ty += LH_SMALL
    for it in l["items"]:
        lab = str(it.get("label", ""))
        out.append(svg_text(tx, ty, lab, T_SMALL, INK, bold=True))
        out.append(svg_text(tx + text_w(lab, T_SMALL, True) + 6, ty, it.get("value", ""), T_SMALL, MUTED, mono=True))
        ty += LH_SMALL
    return "".join(out)


# ---------------------------------------------------------------- arrows
def arrow_head(p_prev, p_end, color):
    (x0, y0), (x1, y1) = p_prev, p_end
    dx, dy = x1 - x0, y1 - y0
    n = (dx * dx + dy * dy) ** 0.5 or 1
    ux, uy = dx / n, dy / n
    L, Hh = 6.5, 3.2
    bx, by = x1 - ux * L, y1 - uy * L
    return (f'<polygon points="{x1:.1f},{y1:.1f} {bx - uy * Hh:.1f},{by + ux * Hh:.1f} '
            f'{bx + uy * Hh:.1f},{by - ux * Hh:.1f}" fill="{color}"/>')


def simplify(pts):
    out = []
    for p in pts:
        if out and abs(out[-1][0] - p[0]) < 0.3 and abs(out[-1][1] - p[1]) < 0.3:
            continue
        out.append(p)
    return out


def draw_path(pts, color, dashed=False, both=False):
    pts = simplify(pts)
    if len(pts) < 2:
        return ""
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    s = (f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="1.25" stroke-linejoin="round"'
         + (' stroke-dasharray="4 3"' if dashed else "") + "/>")
    s += arrow_head(pts[-2], pts[-1], color)
    if both:
        s += arrow_head(pts[1], pts[0], color)
    return s


def badge_pos(pts, taken):
    """Pick a point on the longest segments that is not too close to earlier badges."""
    pts = simplify(pts)
    segs = []
    for a, b in zip(pts, pts[1:]):
        ln = abs(a[0] - b[0]) + abs(a[1] - b[1])
        segs.append((ln, a, b))
    segs.sort(key=lambda s: -s[0])
    cands = []
    for ln, a, b in segs:
        if ln < 14:
            continue
        for f in ((0.5,) if ln < 40 else (0.5, 0.3, 0.7, 0.18, 0.82)):
            cands.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    if not cands:
        a, b = pts[0], pts[-1]
        cands = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
    for c in cands:
        if all(abs(c[0] - t[0]) > 17 or abs(c[1] - t[1]) > 17 for t in taken):
            taken.append(c)
            return c
    taken.append(cands[0])
    return cands[0]


def draw_badge(x, y, n, color):
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7.6" fill="{color}" stroke="#fff" stroke-width="1.4"/>'
            + svg_text(x, y + 3.1, n, 8.6, "#fff", bold=True, anchor="middle"))


# ---------------------------------------------------------------- architecture diagram
GUT = 42        # gap between zone columns
ZPAD = 12       # zone side padding
ZTOP = 24       # zone top padding (holds the top routing lane)
ROWGAP = 24     # gap between node rows
NODEGAP = 16


def zone_rows(zone):
    if "rows" in zone:
        return [list(r) for r in zone["rows"]]
    return [[n] for n in zone.get("nodes", [])]


def layout_zone(zone, x, y, w):
    """Lay out nodes in a zone. Returns zone height."""
    rows = zone_rows(zone)
    zone["_rows"] = rows
    inner = w - 2 * ZPAD
    cy = y + ZTOP
    for ri, row in enumerate(rows):
        k = len(row)
        nw = (inner - NODEGAP * (k - 1)) / k
        rh = 0
        for node in row:
            rh = max(rh, measure_node(node, nw))
        for ci, node in enumerate(row):
            node["_x"] = x + ZPAD + ci * (nw + NODEGAP)
            node["_y"] = cy
            node["_w"] = nw
            node["_h"] = rh
            node["_row"] = ri
        cy += rh + ROWGAP
    h = cy - ROWGAP + ZPAD - y if rows else ZTOP + ZPAD
    zone["_x"], zone["_y"], zone["_w"], zone["_h"] = x, y, w, h
    return h


def stretch_zone(zone, h):
    """Spread rows vertically so that the zone fills height h."""
    rows = zone["_rows"]
    extra = h - zone["_h"]
    zone["_h"] = h
    if extra <= 0 or len(rows) < 2:
        return
    step = min(extra / (len(rows) - 1), 60)
    for ri, row in enumerate(rows):
        for node in row:
            node["_y"] += step * ri


def build_architecture(spec):
    zones = spec.get("zones", [])
    if not zones:
        raise SystemExit("Spec error: an architecture spec needs at least one zone.")
    bottom = spec.get("bottom")
    for i, z in enumerate(zones):
        z.setdefault("color", DEFAULT_COLORS[i % len(DEFAULT_COLORS)])
    if bottom:
        bottom.setdefault("color", "grey")

    top = 16
    total_w = sum(float(z.get("width", 1)) for z in zones)
    avail = W - GUT * (len(zones) - 1)
    x = 0
    for i, z in enumerate(zones):
        zw = avail * float(z.get("width", 1)) / total_w
        layout_zone(z, x, top, zw)
        z["_i"] = i
        x += zw + GUT
    zh = max(z["_h"] for z in zones)
    for z in zones:
        stretch_zone(z, zh)
    gut_x = [zones[i]["_x"] + zones[i]["_w"] + GUT / 2 for i in range(len(zones) - 1)]
    band_gap = 34
    height = top + zh
    if bottom:
        layout_zone(bottom, 0, top + zh + band_gap, W)
        bottom["_i"] = "bottom"
        height = bottom["_y"] + bottom["_h"]

    nodes = {}
    for z in zones + ([bottom] if bottom else []):
        for row in z["_rows"]:
            for n in row:
                if "id" not in n:
                    n["id"] = "_auto%d" % len(nodes)
                if n["id"] in nodes:
                    warn(f'Duplicate node id "{n["id"]}".')
                n["_zone"] = z
                nodes[n["id"]] = n

    # ---- plan flows: which side each end uses
    flows = []
    for f in spec.get("flows", []):
        a, b = nodes.get(f.get("from")), nodes.get(f.get("to"))
        if not a or not b:
            warn(f'Flow {f.get("n", "")}: unknown node id "{f.get("from")}" or "{f.get("to")}". Skipped.')
            continue
        flows.append(plan_flow(f, a, b, zones, bottom))

    # ---- allocate ports along node sides, and tracks in gutters
    ports = {}
    for fl in flows:
        for end, node, side, other in (("a", fl["a"], fl["sa"], fl["b"]), ("b", fl["b"], fl["sb"], fl["a"])):
            ports.setdefault((node["id"], side), []).append((fl, end, other))
    for (nid, side), lst in ports.items():
        node = nodes[nid]
        if side in ("left", "right"):
            lst.sort(key=lambda t: t[2]["_y"] + t[2]["_h"] / 2)
        else:
            lst.sort(key=lambda t: t[2]["_x"] + t[2]["_w"] / 2)
        k = len(lst)
        for i, (fl, end, _o) in enumerate(lst):
            frac = (i + 1) / (k + 1)
            if side == "left":
                p = (node["_x"], node["_y"] + node["_h"] * frac)
            elif side == "right":
                p = (node["_x"] + node["_w"], node["_y"] + node["_h"] * frac)
            elif side == "top":
                p = (node["_x"] + node["_w"] * frac, node["_y"])
            else:
                p = (node["_x"] + node["_w"] * frac, node["_y"] + node["_h"])
            fl["p" + end] = p
    tracks = {}
    for fl in flows:
        for g in fl["guts"]:
            tracks.setdefault(g, []).append(fl)
    track_x = {}
    for g, lst in tracks.items():
        k = len(lst)
        sp = min(8, (GUT - 12) / max(k, 1))
        for i, fl in enumerate(lst):
            track_x[(g, id(fl))] = gut_x[g] + (i - (k - 1) / 2) * sp
    lane_count = {"top": 0, "band": 0}

    arrows, badges, taken, pending = [], [], [], []
    for fl in flows:
        pts = route_flow(fl, zones, bottom, track_x, lane_count, top, zh, band_gap)
        pal = PALETTE.get(fl["a"]["_zone"]["color"], PALETTE["blue"])
        f = fl["f"]
        arrows.append(draw_path(pts, pal["dark"], dashed=f.get("style") == "dashed", both=bool(f.get("both"))))
        if f.get("n") is not None:
            sp = simplify(pts)
            plen = sum(abs(q[0] - r[0]) + abs(q[1] - r[1]) for q, r in zip(sp, sp[1:]))
            pending.append((plen, pts, f["n"], pal["dark"]))
    for _plen, pts, n, col in sorted(pending, key=lambda t: t[0]):   # short paths have fewest options
        bx, by = badge_pos(pts, taken)
        badges.append(draw_badge(bx, by, n, col))

    out = []
    for z in zones + ([bottom] if bottom else []):
        pal = PALETTE.get(z["color"])
        if not pal:
            warn(f'Unknown colour "{z["color"]}". Valid: {", ".join(PALETTE)}')
            pal = PALETTE["blue"]
            z["color"] = "blue"
        out.append(f'<rect x="{z["_x"] + 0.6:.1f}" y="{z["_y"]:.1f}" width="{z["_w"] - 1.2:.1f}" height="{z["_h"]:.1f}" rx="7" '
                   f'fill="{pal["bg"]}" stroke="{pal["line"]}" stroke-width="1" stroke-dasharray="4 3"/>')
        out.append(svg_text(z["_x"] + 2, z["_y"] - 5, str(z.get("label", "")).upper(), 7.2, pal["dark"],
                            bold=True, mono=True, spacing=0.9))
    out.extend(arrows)
    for z in zones + ([bottom] if bottom else []):
        pal = PALETTE[z["color"]]
        for row in z["_rows"]:
            for n in row:
                out.append(draw_node(n, pal))
    out.extend(badges)

    # legend
    ly = height + 20
    lx = 2
    out.append(svg_text(lx, ly, "COLOURS", 7.2, MUTED, bold=True, mono=True, spacing=0.9))
    lx += 62
    for z in zones + ([bottom] if bottom else []):
        pal = PALETTE[z["color"]]
        lab = z.get("legend") or str(z.get("label", "")).title()
        out.append(f'<rect x="{lx:.1f}" y="{ly - 7.5:.1f}" width="9" height="9" rx="2" fill="{pal["dark"]}"/>')
        out.append(svg_text(lx + 13, ly, lab, 8, MUTED))
        lx += 13 + text_w(lab, 8) + 18
    height = ly + 8

    # checks
    step_ns = {str(s.get("n")) for s in spec.get("steps", [])}
    flow_ns = {str(f.get("n")) for f in spec.get("flows", []) if f.get("n") is not None}
    for n in sorted(flow_ns - step_ns):
        warn(f"Flow {n} is on the diagram but has no entry in the step-by-step text.")
    for n in sorted(step_ns - flow_ns):
        warn(f"Step {n} is in the text but no flow on the diagram carries that number.")
    return svg_wrap(out, height)


def plan_flow(f, a, b, zones, bottom):
    za, zb = a["_zone"], b["_zone"]
    fl = {"f": f, "a": a, "b": b, "guts": []}
    ia, ib = za["_i"], zb["_i"]
    if ia == "bottom" and ib == "bottom":
        fl["kind"] = "row"
        fl["sa"], fl["sb"] = ("right", "left") if a["_x"] < b["_x"] else ("left", "right")
    elif ia == "bottom" or ib == "bottom":
        up, lo = (b, a) if ia == "bottom" else (a, b)   # up = node in a column zone
        fl["kind"] = "band"
        fl["up_is_a"] = up is a
        zu = up["_zone"]
        last_row = up["_row"] == len(zu["_rows"]) - 1
        if last_row:
            s_up = "bottom"
        else:
            cands = []
            if zu["_i"] > 0:
                cands.append(("left", zu["_i"] - 1, zu["_x"]))
            if zu["_i"] < len(zones) - 1:
                cands.append(("right", zu["_i"], zu["_x"] + zu["_w"]))
            if not cands:
                s_up = "bottom"
            else:
                lcx = lo["_x"] + lo["_w"] / 2
                side, g, _ = min(cands, key=lambda c: abs(c[2] - lcx))
                s_up = unblock(up, side, None)
                fl["guts"] = [g]
        if up is a:
            fl["sa"], fl["sb"] = s_up, "top"
        else:
            fl["sa"], fl["sb"] = "top", s_up
    elif ia == ib:
        if a["_row"] == b["_row"]:
            fl["kind"] = "row"
            fl["sa"], fl["sb"] = ("right", "left") if a["_x"] < b["_x"] else ("left", "right")
        else:
            fl["kind"] = "col"
            fl["sa"], fl["sb"] = ("bottom", "top") if a["_row"] < b["_row"] else ("top", "bottom")
    else:
        right = ib > ia
        fl["sa"], fl["sb"] = ("right", "left") if right else ("left", "right")
        fl["sa"] = unblock(a, fl["sa"], b)
        fl["sb"] = unblock(b, fl["sb"], a)
        if abs(ib - ia) == 1:
            fl["kind"] = "adj"
            fl["guts"] = [min(ia, ib)]
        else:
            fl["kind"] = "far"
            fl["guts"] = [ia, ib - 1] if right else [ia - 1, ib]
    return fl


def unblock(node, side, other):
    """If another node in the same row sits on that side, leave through the top or bottom instead."""
    row = node["_zone"]["_rows"][node["_row"]]
    idx = row.index(node)
    blocked = (side == "right" and idx < len(row) - 1) or (side == "left" and idx > 0)
    if not blocked:
        return side
    if other is None:
        return "bottom"
    return "bottom" if other["_y"] + other["_h"] / 2 > node["_y"] + node["_h"] / 2 else "top"


def stub(node, side, p, lanes):
    """Points from a port to the height at which the line may travel sideways."""
    if side in ("left", "right"):
        return [p]
    key = (id(node["_zone"]), node["_row"], side)
    k = lanes.get(key, 0)
    lanes[key] = k + 1
    off = 7 + (k % 3) * 5
    return [p, (p[0], p[1] + off if side == "bottom" else p[1] - off)]


def route_flow(fl, zones, bottom, track_x, lane_count, top, zh, band_gap):
    pa, pb = fl["pa"], fl["pb"]
    kind = fl["kind"]
    if kind == "row":
        my = (pa[1] + pb[1]) / 2
        return [(pa[0], my), (pb[0], my)]
    if kind == "col":
        a, b = fl["a"], fl["b"]
        lo = max(a["_x"], b["_x"]) + 8
        hi = min(a["_x"] + a["_w"], b["_x"] + b["_w"]) - 8
        if lo <= hi:
            x = min(max((pa[0] + pb[0]) / 2, lo), hi)
            return [(x, pa[1]), (x, pb[1])]
        my = pa[1] + (ROWGAP / 2 if pb[1] > pa[1] else -ROWGAP / 2)
        return [pa, (pa[0], my), (pb[0], my), pb]
    lanes = lane_count.setdefault("stubs", {})
    if kind == "adj":
        gx = track_x[(fl["guts"][0], id(fl))]
        sa, sb = stub(fl["a"], fl["sa"], pa, lanes), stub(fl["b"], fl["sb"], pb, lanes)
        ya, yb = sa[-1][1], sb[-1][1]
        if len(sa) == 1 and len(sb) == 1 and abs(ya - yb) < 3:
            return [pa, (pb[0], pa[1])]
        return sa + [(gx, ya), (gx, yb)] + sb[::-1]
    if kind == "far":
        g1 = track_x[(fl["guts"][0], id(fl))]
        g2 = track_x[(fl["guts"][1], id(fl))]
        sa, sb = stub(fl["a"], fl["sa"], pa, lanes), stub(fl["b"], fl["sb"], pb, lanes)
        ya, yb = sa[-1][1], sb[-1][1]
        ly = top + 6 + (lane_count["top"] % 3) * 5
        lane_count["top"] += 1
        return sa + [(g1, ya), (g1, ly), (g2, ly), (g2, yb)] + sb[::-1]
    # band: between a column-zone node and a bottom-band node
    up_p, lo_p = (pa, pb) if fl["up_is_a"] else (pb, pa)
    ly = top + zh + band_gap / 2 + ((lane_count["band"] % 3) - 1) * 6
    lane_count["band"] += 1
    if fl["guts"]:
        gx = track_x[(fl["guts"][0], id(fl))]
        up = fl["a"] if fl["up_is_a"] else fl["b"]
        su = stub(up, fl["sa"] if fl["up_is_a"] else fl["sb"], up_p, lanes)
        pts = su + [(gx, su[-1][1]), (gx, ly), (lo_p[0], ly), lo_p]
    else:
        pts = [up_p, (up_p[0], ly), (lo_p[0], ly), lo_p]
    return pts if fl["up_is_a"] else pts[::-1]


def svg_wrap(parts, height):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 0 {W + 8} {height:.0f}" width="100%" '
            f'role="img">' + "".join(parts) + "</svg>")


# ---------------------------------------------------------------- journey diagram
def build_journey(spec):
    stages = spec.get("stages", [])
    if not stages:
        raise SystemExit("Spec error: a journey spec needs at least one stage.")
    actors = {a["id"]: a for a in spec.get("actors", [])}
    for i, a in enumerate(spec.get("actors", [])):
        a.setdefault("color", DEFAULT_COLORS[i % len(DEFAULT_COLORS)])
        if a["color"] not in PALETTE:
            warn(f'Unknown colour "{a["color"]}" for actor "{a["id"]}".')
            a["color"] = "blue"
    per_row = int(spec.get("per_row", 5))
    per_row = max(3, min(per_row, 6))
    MARG, GAP = 26, 26
    cw = (W - 2 * MARG - GAP * (per_row - 1)) / per_row
    cards = []
    for si, st in enumerate(stages):
        for step in st.get("steps", []):
            step["_stage"] = si
            cards.append(step)
    seen = set()
    for i, c in enumerate(cards):
        c.setdefault("n", i + 1)
        if str(c["n"]) in seen:
            warn(f'Duplicate step number {c["n"]}.')
        seen.add(str(c["n"]))
        if c.get("actor") and c["actor"] not in actors:
            warn(f'Step {c["n"]}: unknown actor "{c["actor"]}".')

    def measure(c):
        tw = cw - 20
        title = wrap(c.get("title", ""), 10, cw - 36 - (26 if c.get("icon") else 0), bold=True)
        lines = []
        for ln in c.get("lines", []):
            lines.extend(wrap(ln, T_SMALL, tw))
        alt = wrap("If not: " + c["alt"], 7.6, tw) if c.get("alt") else []
        h = 12 + max(len(title) * 12, 16) + 3 + len(lines) * LH_SMALL + (4 + len(alt) * 9.6 if alt else 0) + 24
        c["_l"] = {"title": title, "lines": lines, "alt": alt}
        return h

    rows = [cards[i:i + per_row] for i in range(0, len(cards), per_row)]
    out, arrows = [], []
    y = 20
    prev = None
    LABEL_H, BPAD = 16, 9
    for row in rows:
        rh = max(measure(c) for c in row)
        cy = y + LABEL_H + BPAD
        for ci, c in enumerate(row):
            c["_x"], c["_y"], c["_w"], c["_h"] = MARG + ci * (cw + GAP), cy, cw, rh
        # stage bands for contiguous runs
        runs = []
        for c in row:
            if runs and runs[-1][0] == c["_stage"]:
                runs[-1][1].append(c)
            else:
                runs.append((c["_stage"], [c]))
        for si, rc in runs:
            x0 = rc[0]["_x"] - BPAD
            x1 = rc[-1]["_x"] + cw + BPAD
            out.append(f'<rect x="{x0:.1f}" y="{y + LABEL_H - 2:.1f}" width="{x1 - x0:.1f}" height="{rh + 2 * BPAD + 2:.1f}" rx="7" '
                       f'fill="#F3F5F9" stroke="#B4BCCB" stroke-width="1" stroke-dasharray="4 3"/>')
            label = str(stages[si].get("label", "")).upper()
            if stages[si].get("_drawn"):
                label += " (CONT.)"
            stages[si]["_drawn"] = True
            out.append(svg_text(x0 + 2, y + LABEL_H - 7, label, 7.2, MUTED, bold=True, mono=True, spacing=0.9))
        for c in row:
            if prev is not None:
                col = "#3A4558"
                if prev["_y"] == c["_y"]:
                    my = c["_y"] + rh / 2
                    arrows.append(draw_path([(prev["_x"] + cw, my), (c["_x"], my)], col))
                else:
                    px, py = prev["_x"] + cw, prev["_y"] + prev["_h"] / 2
                    gy = y - 4
                    rx = min(px + 16, W - 3)
                    lx = 5
                    arrows.append(draw_path([(px, py), (rx, py), (rx, gy), (lx, gy),
                                             (lx, c["_y"] + rh / 2), (c["_x"], c["_y"] + rh / 2)], col))
            prev = c
        y = cy + rh + BPAD + 22
    out.extend(arrows)
    for c in cards:
        a = actors.get(c.get("actor"))
        pal = PALETTE[a["color"]] if a else PALETTE["blue"]
        x, cy, h = c["_x"], c["_y"], c["_h"]
        out.append(f'<rect x="{x:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="{h:.1f}" rx="5" fill="#fff" '
                   f'stroke="{pal["dark"]}" stroke-width="1.1"/>')
        out.append(f'<rect x="{x:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="4" rx="2" fill="{pal["dark"]}"/>')
        out.append(draw_badge(x + 17, cy + 20, c["n"], pal["dark"]))
        if c.get("icon"):
            out.append(icon_svg(c["icon"], x + cw - 24, cy + 11, 15, pal["line"]))
        ty = cy + 12 + 10
        tx = x + 30
        for t in c["_l"]["title"]:
            out.append(svg_text(tx, ty, t, 10, INK, bold=True))
            ty += 12
        ty = cy + 12 + max(len(c["_l"]["title"]) * 12, 16) + 3 + 8
        for t in c["_l"]["lines"]:
            out.append(svg_text(x + 10, ty, t, T_SMALL, MUTED))
            ty += LH_SMALL
        if c["_l"]["alt"]:
            ty += 4
            for t in c["_l"]["alt"]:
                out.append(svg_text(x + 10, ty, t, 7.6, PALETTE["red"]["dark"], italic=True))
                ty += 9.6
        if a:
            out.append(svg_text(x + 10, cy + h - 8, str(a.get("label", a["id"])).upper(), 6.8, pal["dark"],
                                bold=True, mono=True, spacing=0.8))
    ly = y + 2
    lx = 2
    if actors:
        out.append(svg_text(lx, ly, "WHO DOES IT", 7.2, MUTED, bold=True, mono=True, spacing=0.9))
        lx += 84
        for a in actors.values():
            pal = PALETTE[a["color"]]
            lab = a.get("label", a["id"])
            out.append(f'<rect x="{lx:.1f}" y="{ly - 7.5:.1f}" width="9" height="9" rx="2" fill="{pal["dark"]}"/>')
            out.append(svg_text(lx + 13, ly, lab, 8, MUTED))
            lx += 13 + text_w(lab, 8) + 18
        y = ly + 8
    for c in cards:
        if not c.get("points"):
            warn(f'Step {c["n"]} ("{c.get("title", "")}") has no "points" for the text section.')
    return svg_wrap(out, y), cards


# ---------------------------------------------------------------- HTML document
CSS = """
@page { size: A4; margin: 17mm 17mm 16mm 17mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: %(sans)s; color: #1B2333; font-size: 10.6pt; line-height: 1.5; }
.kicker { font-family: %(mono)s; font-size: 8pt; letter-spacing: .22em; color: #5F6B7D; text-transform: uppercase; font-weight: 700; margin: 0 0 9pt; }
h1 { font-size: 19.5pt; line-height: 1.2; margin: 0 0 5pt; font-weight: 700; }
.intro { color: #5F6B7D; font-size: 10.8pt; margin: 0 0 20pt; }
.intro strong, .glance strong, .closing strong { color: #3A4558; }
.diagram { margin: 0 0 14pt; break-inside: avoid; }
.diagram svg { display: block; width: 100%%; height: auto; }
.glance { color: #5F6B7D; font-size: 9.9pt; margin: 0 0 20pt; }
hr { border: 0; border-top: 1px solid #C9CED8; margin: 0 0 20pt; }
h2 { font-size: 14.5pt; margin: 0 0 16pt; font-weight: 700; break-after: avoid; }
.stage { font-family: %(mono)s; font-size: 7.6pt; letter-spacing: .2em; color: #5F6B7D; text-transform: uppercase; font-weight: 700; margin: 4pt 0 10pt; padding-bottom: 3pt; border-bottom: 1px dashed #C9CED8; break-after: avoid; }
.step { margin: 0 0 15pt; break-inside: avoid; max-width: 155mm; }
.step-head { display: flex; align-items: center; gap: 6pt; margin-bottom: 4pt; }
.num { flex: none; width: 15pt; height: 15pt; border: 1.2pt solid #1B2333; border-radius: 50%%; font-size: 8pt; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.step-title { font-size: 11.8pt; font-weight: 700; }
.tag { font-family: %(mono)s; font-size: 6.8pt; letter-spacing: .2em; color: #5F6B7D; text-transform: uppercase; font-weight: 700; margin-left: 4pt; }
.who { font-size: 8.4pt; color: #5F6B7D; margin: 0 0 2pt 21pt; }
ul { margin: 0; padding: 0 0 0 15pt; list-style: none; }
li { position: relative; padding-left: 10pt; margin: 0 0 3.5pt; font-size: 9.9pt; }
li::before { content: "\\2022"; position: absolute; left: 0; color: #1B2333; font-size: 8pt; top: 1.2pt; }
li.alt { color: #A63A3A; }
.closing { color: #5F6B7D; font-size: 9.9pt; margin: 20pt 0 0; break-inside: avoid; }
.footer { margin-top: 18pt; font-family: %(mono)s; font-size: 6.8pt; letter-spacing: .12em; color: #8A93A2; text-transform: uppercase; }
""" % {"sans": SANS, "mono": MONO}


def step_html(n, title, tag, points, who=None, alt=None):
    h = ['<div class="step"><div class="step-head">', f'<span class="num">{esc(n)}</span>',
         f'<span class="step-title">{esc(title)}</span>']
    if tag:
        h.append(f'<span class="tag">{esc(tag)}</span>')
    h.append("</div>")
    h.append("<ul>")
    for p in points or []:
        h.append(f"<li>{inline_md(p)}</li>")
    if alt:
        h.append(f'<li class="alt">If not: {inline_md(alt)}</li>')
    h.append("</ul></div>")
    return "".join(h)


def build_html(spec):
    kind = spec.get("type", "architecture")
    if kind == "journey":
        svg, cards = build_journey(spec)
        default_kicker, default_h2 = "USER JOURNEY", "The journey, step by step"
        actors = {a["id"]: a for a in spec.get("actors", [])}
        body = []
        last = None
        for c in cards:
            if c["_stage"] != last:
                last = c["_stage"]
                body.append(f'<div class="stage">{esc(spec["stages"][last].get("label", ""))}</div>')
            tag = c.get("tag") or (actors.get(c.get("actor"), {}).get("label", ""))
            body.append(step_html(c["n"], c.get("title", ""), tag, c.get("points"), alt=c.get("alt")))
        steps = "".join(body)
        glance_lead = "Journey at a glance."
    elif kind == "architecture":
        svg = build_architecture(spec)
        default_kicker, default_h2 = "SYSTEM ARCHITECTURE", "How it works, point by point"
        steps = "".join(step_html(s.get("n", ""), s.get("title", ""), s.get("tag"), s.get("points"))
                        for s in spec.get("steps", []))
        glance_lead = "Architecture at a glance."
    else:
        raise SystemExit('Spec error: "type" must be "architecture" or "journey".')
    for key in ("project", "title", "intro"):
        if not spec.get(key):
            warn(f'Spec has no "{key}".')
    parts = ["<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>{esc(spec.get('title', 'Document'))}</title><style>{CSS}</style></head><body>",
             f'<p class="kicker">{esc(spec.get("project", ""))} &nbsp;/&nbsp; {esc(spec.get("kicker", default_kicker))}</p>',
             f'<h1>{esc(spec.get("title", ""))}</h1>']
    if spec.get("intro"):
        parts.append(f'<p class="intro">{inline_md(spec["intro"])}</p>')
    parts.append(f'<div class="diagram">{svg}</div>')
    if spec.get("glance"):
        parts.append(f'<p class="glance"><strong>{esc(spec.get("glance_lead", glance_lead))}</strong> {inline_md(spec["glance"])}</p>')
    parts.append("<hr>")
    parts.append(f'<h2>{esc(spec.get("steps_heading", default_h2))}</h2>')
    parts.append(steps)
    cl = spec.get("closing")
    if cl:
        parts.append(f'<p class="closing"><strong>{esc(cl.get("title", ""))}</strong> {inline_md(cl.get("text", ""))}</p>')
    if spec.get("footer"):
        parts.append(f'<p class="footer">{esc(spec["footer"])}</p>')
    parts.append("</body></html>")
    return "".join(parts)


# ---------------------------------------------------------------- PDF / PNG output
def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(p):
            return p
    return None


def html_to_pdf(html_path, pdf_path):
    url = "file://" + os.path.abspath(html_path)
    chrome = find_chrome()
    if chrome:
        with tempfile.TemporaryDirectory() as prof:
            cmd = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                   f"--user-data-dir={prof}", f"--print-to-pdf={os.path.abspath(pdf_path)}", url]
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
            except Exception:
                pass
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000:
            return "chrome"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page()
            pg.goto(url)
            pg.pdf(path=pdf_path, format="A4", print_background=True, prefer_css_page_size=True)
            b.close()
        return "playwright"
    except Exception:
        pass
    try:
        import weasyprint
        weasyprint.HTML(filename=html_path).write_pdf(pdf_path)
        return "weasyprint"
    except Exception:
        pass
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out", required=True, help="Output .pdf path (an .html file is written next to it)")
    ap.add_argument("--png", help="Also write a PNG preview of page 1 (needs pdftoppm)")
    ap.add_argument("--list-icons", action="store_true")
    args = ap.parse_args()
    if args.list_icons:
        print(", ".join(ICON_NAMES))
        return
    with open(args.spec, encoding="utf-8") as fh:
        spec = json.load(fh)
    doc = build_html(spec)
    base = os.path.splitext(args.out)[0]
    html_path = base + ".html"
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("HTML:", html_path)
    engine = html_to_pdf(html_path, base + ".pdf")
    if engine:
        print(f"PDF:  {base}.pdf  (via {engine})")
        if args.png and shutil.which("pdftoppm"):
            pre = os.path.splitext(args.png)[0]
            subprocess.run(["pdftoppm", "-png", "-r", "110", base + ".pdf", pre], check=False)
            print(f"PNG:  {pre}-<page>.png")
    else:
        print("PDF:  NOT CREATED - no PDF engine found (Chrome, Playwright or WeasyPrint). "
              "Deliver the HTML, or install one: pip install weasyprint")
    if WARNINGS:
        print("\nWARNINGS:")
        for w in WARNINGS:
            print(" -", w)
    else:
        print("\nNo warnings.")
    sys.exit(0 if engine else 2)


if __name__ == "__main__":
    main()
