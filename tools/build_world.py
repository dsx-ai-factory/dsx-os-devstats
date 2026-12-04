# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Builds site/world.json, the outlines the Countries map draws, from Natural Earth (public domain) via the world-atlas package.

    curl -o countries-110m.json https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-110m.json
    python3 tools/build_world.py countries-110m.json

Only needed to change the map; site/world.json is committed. The page draws these paths as inline SVG, so nothing is loaded from
outside. The world-atlas license notice is in NOTICES at the repository root; keep it with world.json. Names are the ones in config/locations.yml, so a country there lines up with its outline.
"""
import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WIDTH = 1000
RENAME = {  # the atlas's name -> the name in config/locations.yml
    "United States of America": "United States", "Czechia": "Czech Republic", "Dominican Rep.": "Dominican Republic",
    "Bosnia and Herz.": "Bosnia and Herzegovina", "Macedonia": "North Macedonia", "Dem. Rep. Congo": "Democratic Republic of the Congo",
    "Central African Rep.": "Central African Republic", "Eq. Guinea": "Equatorial Guinea", "S. Sudan": "South Sudan", "eSwatini": "Eswatini",
    "Solomon Is.": "Solomon Islands", "Côte d'Ivoire": "Ivory Coast",
}
SKIP = {"Antarctica"}
MARKERS = {  # too small for the outlines: a dot instead (lat, lon)
    "Singapore": (1.35, 103.8), "Hong Kong": (22.3, 114.2), "Macau": (22.2, 113.55), "Malta": (35.9, 14.4), "Bahrain": (26.0, 50.55), "Mauritius": (-20.3, 57.6),
}
A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796


def equal_earth(lon, lat):
    """Equal Earth projection (equal-area, so shading by count is not skewed by size) -> unit-ish coordinates."""
    lam, phi = math.radians(lon), math.radians(lat)
    t = math.asin(math.sqrt(3) / 2 * math.sin(phi))
    t2, t6 = t * t, t ** 6
    x = 2 * math.sqrt(3) * lam * math.cos(t) / (3 * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = t * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def decode_arcs(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    return arcs


def ring(indices, arcs):
    pts = []
    for i in indices:
        seg = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(seg if not pts else seg[1:])
    return pts


def unwrap(coords):
    """Make longitudes continuous along a ring, so one that crosses the 180 line runs past it instead of jumping across the whole map."""
    out, offset, prev = [], 0, None
    for lon, lat in coords:
        if prev is not None and lon - prev > 180:
            offset -= 360
        elif prev is not None and lon - prev < -180:
            offset += 360
        prev = lon
        out.append((lon + offset, lat))
    return out


def main(path):
    topo = json.loads(Path(path).read_text(encoding="utf-8"))
    arcs = decode_arcs(topo)
    known = set(yaml.safe_load((ROOT / "config" / "locations.yml").read_text(encoding="utf-8"))["countries"])
    x_max = equal_earth(180, 0)[0]
    scale = WIDTH / (2 * x_max)
    y_top, y_bottom = equal_earth(0, 84)[1], equal_earth(0, -58)[1]  # no Antarctica: the map runs from 84 N to 58 S

    def project(lon, lat):
        x, y = equal_earth(lon, lat)
        return (x + x_max) * scale, (y_top - y) * scale  # screen y runs down from the top of the map

    shapes = []
    for g in topo["objects"]["countries"]["geometries"]:
        name = g["properties"]["name"]
        if name in SKIP:
            continue
        name = RENAME.get(name, name)
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        d = []
        for poly in polys:
            for r in poly:
                coords = unwrap(ring(r, arcs))
                lons = [lon for lon, _ in coords]
                shifts = [0] + ([-360] if max(lons) > 180 else []) + ([360] if min(lons) < -180 else [])  # a ring over the 180 line is drawn on both edges
                for shift in shifts:
                    pts = [project(lon + shift, lat) for lon, lat in coords]
                    d.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z")
        shapes.append({"name": name, "known": name in known, "d": "".join(d)})
    markers = [{"name": n, "x": round(project(lon, lat)[0], 1), "y": round(project(lon, lat)[1], 1)} for n, (lat, lon) in MARKERS.items()]
    missing = sorted(known - {s["name"] for s in shapes} - set(MARKERS))
    if missing:
        sys.exit(f"no outline or marker for: {', '.join(missing)}")
    h = round((y_top - y_bottom) * scale, 1)
    out = {"width": WIDTH, "height": h, "shapes": [{"name": s["name"], "d": s["d"]} for s in shapes], "markers": markers}
    (ROOT / "site" / "world.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(shapes)} outlines, {len(markers)} markers, {Path(ROOT / 'site' / 'world.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
