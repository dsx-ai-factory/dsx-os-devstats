# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Country from the free-text location of a GitHub profile, using config/locations.yml. Offline: no text is sent anywhere."""
import re
import unicodedata
from pathlib import Path

import yaml


def norm(text):
    """Lower case, no accents, punctuation turned into spaces ("São Paulo, SP" -> "sao paulo sp")."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    t = t.replace("'", "").replace(".", "")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9, ]+", " ", t)).strip()


def load_locations(path):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    names, cities, codes = {}, {}, {}
    for country, c in (cfg.get("countries") or {}).items():
        for n in [country, *(c.get("aliases") or [])]:
            names[norm(n)] = country
        for n in c.get("cities") or []:
            cities[norm(n)] = country
        codes[str(c["code"]).lower()] = country
    states = {norm(n): code for n, code in (cfg.get("us_states") or {}).items()}
    state_codes = {c.lower() for c in states.values()}
    return {"names": names, "cities": cities, "codes": codes, "states": states, "state_codes": state_codes}


def country_of(text, loc):
    """The country a location names, or None when it names none (or none we know). Read from the last comma-separated part backwards."""
    t = norm(text)
    if not t:
        return None
    parts = [p.strip() for p in t.split(",") if p.strip()]
    for p in reversed(parts):  # a country name, or a longer form like "bay area, united states"
        if p in loc["names"]:
            return loc["names"][p]
    for p in reversed(parts):
        if p in loc["states"]:
            return "United States"
    code = parts[-1] if len(parts) > 1 and len(parts[-1]) == 2 else None  # "Pune, IN", "Austin, TX": only after a place name
    if code:
        state, country = code in loc["state_codes"], loc["codes"].get(code)
        if state and not country:
            return "United States"
        if country and not state:
            return country
        if state and country:  # CA, DE, IN...: a state or a country; a city in the text that belongs to that country decides, else the state
            return country if any(loc["cities"].get(p) == country for p in parts[:-1]) else "United States"
    for p in reversed(parts):
        if p in loc["cities"]:
            return loc["cities"][p]
    # a place named inside other words: "Greater London Area", "Remote - Berlin"
    words = f" {' '.join(parts)} "
    for table in ("names", "cities"):
        for name in sorted(loc[table], key=len, reverse=True):
            if len(name) > 3 and f" {name} " in words:
                return loc[table][name]
    return None
