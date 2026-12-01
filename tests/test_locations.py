# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
import locations  # noqa: E402


class CountryOfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loc = locations.load_locations(ROOT / "config" / "locations.yml")

    def check(self, cases):
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(locations.country_of(text, self.loc), expected)

    def test_country_names_and_aliases(self):
        self.check({"India": "India", "usa": "United States", "U.S.A.": "United States", "UK": "United Kingdom", "Deutschland": "Germany",
                    "Bangalore, India": "India", "Tbilisi, Georgia": "Georgia", "Munich, Bavaria, Germany": "Germany"})

    def test_cities_and_regions_without_a_country(self):
        self.check({"Bengaluru": "India", "São Paulo": "Brazil", "Zürich": "Switzerland", "Tel Aviv": "Israel", "Shenzhen, Guangdong": "China",
                    "Greater London Area": "United Kingdom", "Remote - Berlin": "Germany"})

    def test_us_states(self):
        self.check({"Austin, TX": "United States", "Paris, Texas": "United States", "Seattle, WA": "United States", "Washington, DC": "United States",
                    "San Francisco, CA": "United States", "Dublin, CA": "United States"})

    def test_two_letter_codes_shared_by_a_state_and_a_country(self):
        # a city that belongs to the country decides; otherwise the state
        self.check({"Berlin, DE": "Germany", "Pune, IN": "India", "Toronto, CA": "Canada", "Cambridge, MA": "United States", "Cambridge, UK": "United Kingdom"})

    def test_what_names_no_country_is_none(self):
        self.check({"": None, None: None, "Remote": None, "Earth": None, "Worldwide 🌍": None, "somewhere over the rainbow": None})

    def test_every_country_has_a_unique_code(self):
        import yaml
        cfg = yaml.safe_load((ROOT / "config" / "locations.yml").read_text(encoding="utf-8"))
        codes = [str(c["code"]) for c in cfg["countries"].values()]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertTrue(all(len(c) == 2 for c in codes))

    def test_every_country_can_be_drawn_on_the_map(self):
        import json
        import yaml
        world = json.loads((ROOT / "site" / "world.json").read_text(encoding="utf-8"))
        drawn = {s["name"] for s in world["shapes"]} | {m["name"] for m in world["markers"]}
        cfg = yaml.safe_load((ROOT / "config" / "locations.yml").read_text(encoding="utf-8"))
        self.assertEqual(sorted(set(cfg["countries"]) - drawn), [])  # tools/build_world.py names the ones it lacks
        self.assertEqual(len([s["name"] for s in world["shapes"]]), len({s["name"] for s in world["shapes"]}))

    def test_a_name_belongs_to_one_country(self):
        import yaml
        cfg = yaml.safe_load((ROOT / "config" / "locations.yml").read_text(encoding="utf-8"))
        seen = {}
        for country, c in cfg["countries"].items():
            for n in [country, *c.get("aliases", []), *c.get("cities", [])]:
                key = locations.norm(n)
                self.assertEqual(seen.setdefault(key, country), country, f"'{n}' is listed for two countries")


if __name__ == "__main__":
    unittest.main()
