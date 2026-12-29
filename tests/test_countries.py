"""Check countries.py: the country table, parse(), region_of(), the checks, and their use in build.py and validate.py."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import countries as c
import validate


def row(countries=None, destination="Somewhere", **extra):
    r = {"foundation": "Example Foundation", "program": "Visit", "category": "Research stay abroad",
         "source_file": "international", "amount_max_dkk": 5000, "eligibility": "PhD students",
         "destination": destination, **extra}
    if countries is not None:
        r["countries"] = countries
    r["region"] = build.listing_region(r)
    return r


class TableTests(unittest.TestCase):
    def test_codes_and_regions(self):
        self.assertEqual(len(c.REGION), 250)  # the 249 ISO codes and XK (Kosovo)
        for code, name in c.REGION.items():
            self.assertRegex(code, r"^[A-Z]{2}$")
            self.assertIn(name, c.REGION_NAMES)
        self.assertEqual((c.REGION_NAMES[0], c.REGION_NAMES[-1]), ("Worldwide", "Unspecified"))
        self.assertEqual(build.REGIONS, c.REGION_NAMES)
        self.assertTrue({"DK", "SE", "GB", "DE", "FR", "CH", "AT", "TR", "GL"} <= c.EUROPEAN_CODES)
        self.assertFalse({"IL", "US", "MA"} & c.EUROPEAN_CODES)

    def test_every_country_has_a_name(self):
        named = {line[:2] for line in c._COUNTRY_NAMES.strip().splitlines()}
        self.assertEqual(set(c.REGION) - named, {"GE"})  # Georgia is also a US state
        self.assertEqual(named - set(c.REGION), set())

    def test_template_uses_known_regions(self):
        """The map places, flags and shapes in template.html use the region names of countries.py."""
        t = (ROOT / "template.html").read_text(encoding="utf-8")
        for name in ("GEO", "FLAGS"):
            body = re.search(r"const " + name + r"=\{(.*?)\};", t, re.S).group(1)
            keys = re.findall(r'"([^"]+)":\[', body)
            self.assertTrue(keys, name)
            self.assertEqual(set(keys) - set(c.REGION_NAMES), set(), name)
        shapes = re.findall(r'"([^"]+)":"M', re.search(r'"r":\{(.*?)\}', t, re.S).group(1))
        self.assertIn("Europe", shapes)
        self.assertEqual(set(shapes) - set(c.REGION_NAMES), set())
        self.assertIn('"Latin America":[', t)
        self.assertIn('"Africa":[', t)


class ParseTests(unittest.TestCase):
    def check(self, cases):
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(c.parse(text), expected)

    def test_names_and_forms(self):
        self.check({"Japan": ["JP"], "United Kingdom": ["GB"], "Scotland": ["GB"], "UK": ["GB"], "U.K.": ["GB"],
                    "the Netherlands": ["NL"], "Czech Republic": ["CZ"], "Türkiye": ["TR"], "Côte d’Ivoire": ["CI"],
                    "St. Lucia": ["LC"], "Saint Lucia": ["LC"], "South Korea": ["KR"], "Hong Kong": ["HK"],
                    "Region of Southern Denmark": ["DK"], "Massachusetts": ["US"], "Ontario": ["CA"],
                    "Kosovo": ["XK"], "": [], None: [], "   ": [], 42: []})

    def test_us_only_in_capital_letters(self):
        self.check({"US": ["US"], "US-based laboratories": ["US"], "USA": ["US"], "U.S.A.": ["US"], "U.S.": ["US"],
                    "United States or Canada": ["US", "CA"], "Contact us for details": [], "Tell us": [],
                    "US Virgin Islands": ["VI"], "America": ["US"], "American Society for Microbiology": []})

    def test_longest_name_wins(self):
        self.check({"Northern Ireland": ["GB"], "Ireland": ["IE"], "Papua New Guinea": ["PG"], "Guinea": ["GN"],
                    "Guinea-Bissau": ["GW"], "Guinea Bissau": ["GW"], "New South Wales": ["AU"], "Wales": ["GB"],
                    "British Columbia": ["CA"], "New Mexico": ["US"], "Mexico": ["MX"], "South Africa": ["ZA"],
                    "New Jersey": ["US"], "Jersey": ["JE"], "Niger": ["NE"], "Nigeria": ["NG"],
                    "Democratic Republic of the Congo": ["CD"], "Republic of the Congo": ["CG"],
                    "Bosnia and Herzegovina": ["BA"], "New Zealand": ["NZ"], "Indiana University": ["US"]})

    def test_worldwide_words(self):
        self.check({"Worldwide": ["worldwide"], "Abroad (outside Denmark)": ["worldwide"],
                    "Denmark and abroad, with emphasis on exchanges between Denmark and Israel": ["worldwide"],
                    "External course location of your choice": ["worldwide"], "any country": ["worldwide"],
                    "Domestic and international destinations": ["worldwide"],
                    # "world" and "global" alone are not a destination.
                    "World Congress in Singapore": ["SG"], "Global health conference, Kenya": ["KE"],
                    "International conference": []})

    def test_europe_words_and_areas(self):
        self.check({"Europe": ["europe"], "EU member states": ["europe"], "EU-funded stays": ["europe"],
                    "Erasmus+ program countries": ["europe"], "Other COST countries": ["europe"],
                    "Laboratory in an EBSA country": ["europe"], "Laboratory in another FEBS country": ["europe"],
                    "EMBC countries, including Europe, plus India, Singapore and Taiwan": ["europe", "IN", "SG", "TW"],
                    "Nordic and Baltic countries": ["DK", "SE", "NO", "FI", "IS", "EE", "LV", "LT"],
                    "Scandinavia": ["DK", "SE", "NO"], "North America": ["US", "CA", "MX"]})
        self.assertEqual(c.parse("Latin America")[:2], ["BZ", "CR"])
        self.assertIn("BR", c.parse("South America"))
        self.assertTrue(set(c.parse("Africa")) <= {k for k, v in c.REGION.items() if v == "Africa"})
        self.assertNotIn("TR", c.parse("Asia"))  # Turkey's region is Europe

    def test_cities_only_without_a_country(self):
        self.check({"SEB Annual Conference, Glasgow": ["GB"], "Hinxton, UK": ["GB"], "EMBL Heidelberg": ["europe"],
                    "Heidelberg": ["DE"], "Heidelberg, Germany": ["DE"], "London, Ontario": ["CA"],
                    "Cambridge": [], "Boston": [], "Chicago labs": []})

    def test_order_without_repeats(self):
        self.check({"USA, Canada and again the USA": ["US", "CA"],
                    "Keystone meetings in the USA, Canada and Europe, such as Geneva": ["US", "CA", "europe"]})


class RegionTests(unittest.TestCase):
    def test_region_of(self):
        for values, expected in (([], "Unspecified"), (["XX"], "Unspecified"), (["worldwide"], "Worldwide"),
                                 (["DE"], "Germany"), (["CN", "HK"], "China"), (["DK", "SE"], "Nordic countries"),
                                 (["DK", "DE"], "Europe"), (["europe", "DK"], "Europe"), (["GB", "IE"], "Europe"),
                                 (["US", "CA", "europe"], "USA/Canada"), (["europe", "IL"], "Europe"),
                                 (["IL", "europe"], "Other Asia/Middle East"), (["BR"], "Latin America"),
                                 (["KE", "ZA"], "Africa"), (["AQ"], "Antarctica"), (["NZ", "FJ"], "Australia/NZ"),
                                 ("DE", "Unspecified"), ([None, {}, "DE"], "Germany")):
            with self.subTest(values=values):
                self.assertEqual(c.region_of(values), expected)

    def test_destinations_that_had_a_wrong_region(self):
        for destination, expected in {
            "EMBC countries, including Europe, plus India, Singapore and Taiwan": "Europe",
            "Riga, Latvia": "Europe",
            "Ljubljana, Slovenia": "Europe",
            "Laboratory in an EBSA country": "Europe",
            "Keystone meetings in the USA, Canada and Europe, such as Geneva": "USA/Canada",
            "Latin America": "Latin America",
            "Indiana University, Bloomington": "USA/Canada",
            "World Congress, Singapore": "Other Asia/Middle East",
            "Ireland": "Europe",
            "Contact us about the course in Kenya": "Africa",
        }.items():
            with self.subTest(destination=destination):
                self.assertEqual(build.region(destination), expected)

    def test_listing_region_prefers_the_countries_field(self):
        self.assertEqual(row(["DE"], "Boston, USA")["region"], "Germany")
        self.assertEqual(row(None, "Boston, USA")["region"], "USA/Canada")
        self.assertEqual(row(["XX"], "Boston, USA")["region"], "USA/Canada")  # no usable value: the text decides
        self.assertEqual(row(["worldwide"], "Japan")["region"], "Worldwide")
        self.assertEqual(build.listing_countries({"destination": 7}), [])


class FieldTests(unittest.TestCase):
    def test_tokens_are_lenient(self):
        self.assertEqual(c.tokens(["us", "UK", "Europe", "EU", " DE ", "US", "XX", 3, None]), ["US", "GB", "europe", "DE"])
        self.assertEqual(c.tokens(["DE", "worldwide"]), ["worldwide"])
        self.assertEqual(c.tokens("US"), [])
        self.assertEqual(c.tokens(None), [])

    def test_valid_values(self):
        for value in (["US"], ["worldwide"], ["europe", "IL"], ["DE", "FR", "XK"], ["DK"] * 1):
            self.assertEqual(c.problems(value), [], value)

    def test_problems(self):
        def one(value, part):
            found = c.problems(value)
            self.assertEqual(len(found), 1, found)
            self.assertIn(part, found[0])
        one("US", 'must be a list, such as ["US"]')
        one([], 'Use ["worldwide"]')
        one(["UK"], 'Use "GB" for the United Kingdom')
        one(["EL"], 'Use "GR" for Greece')
        one(["EU"], 'Use "europe"')
        one(["Europe"], 'must be in small letters. Use "europe"')
        one(["Worldwide"], 'must be in small letters. Use "worldwide"')
        one(["us"], 'must be in capital letters. Use "US"')
        one(["Germany"], '"Germany" is not a country code. Use "DE"')
        one(["abroad"], 'Use "worldwide"')
        one([" US"], 'has spaces. Use "US"')
        one(["XX"], "ISO 3166-1 alpha-2")
        one([1], "is not a text")
        one(["US", "US", "US"], '"US" is in the list more than once')
        one(["worldwide", "US"], '"worldwide" must be the only value')
        one(["DE"] + [code for code in sorted(c.REGION) if code != "DE"][:30], "has 31 values. Use at most 30")
        self.assertTrue(c._value_problem("x" * 100).startswith('"xxxxxxxx'))
        self.assertLess(len(c._value_problem("x" * 100)), 200)

    def test_overlap(self):
        self.assertTrue(c.overlap(["DE"], ["europe"]))
        self.assertTrue(c.overlap(["europe"], ["DE", "US"]))
        self.assertTrue(c.overlap(["europe"], ["europe"]))
        self.assertTrue(c.overlap(["JP"], ["worldwide"]))
        self.assertFalse(c.overlap(["AT"], ["DE"]))
        self.assertFalse(c.overlap(["europe"], ["IL"]))
        self.assertFalse(c.overlap([], ["DE"]))


class FilterTests(unittest.TestCase):
    def prof(self, destinations):
        return build.profile_filters({"Destinations": destinations})

    def test_profile_places(self):
        p = self.prof("USA and Canada")
        self.assertEqual((p["places"], p["regions"]), ({"US", "CA"}, {"USA/Canada"}))
        self.assertEqual(self.prof("Bosnia and Herzegovina")["places"], {"BA"})
        self.assertEqual(self.prof("Ireland")["places"], {"IE"})  # before 1.3, Ireland turned the filter off
        for value in ("worldwide", "all", "Germany, anywhere", "Narnia", "abroad"):
            self.assertEqual((self.prof(value)["places"], self.prof(value)["regions"]), (set(), set()), value)

    def test_hide_by_countries(self):
        germany = self.prof("Germany")
        self.assertEqual(build.hide_reason(row(["AT"]), germany), "destination: Europe")
        for shown in (["DE"], ["europe"], ["worldwide"], ["AT", "DE"]):
            self.assertIsNone(build.hide_reason(row(shown), germany), shown)
        europe = self.prof("Europe")
        self.assertEqual(build.hide_reason(row(["IL"]), europe), "destination: Other Asia/Middle East")
        self.assertIsNone(build.hide_reason(row(["europe", "IL"]), europe))
        self.assertIsNone(build.hide_reason(row(["GB"]), europe))
        ireland = self.prof("Ireland")
        self.assertIsNone(build.hide_reason(row(["IE"]), ireland))
        self.assertEqual(build.hide_reason(row(["US"]), ireland), "destination: USA/Canada")
        self.assertIsNone(build.hide_reason(row(["US"]), self.prof("worldwide")))

    def test_countries_compare_closer_than_regions(self):
        """Denmark in the profile: a listing only for Sweden is hidden. A listing from an older scan
        without countries keeps the region rule (Nordic countries fit Denmark)."""
        denmark = self.prof("Denmark")
        self.assertEqual(build.hide_reason(row(["SE"], "Sweden"), denmark), "destination: Nordic countries")
        self.assertIsNone(build.hide_reason(row(None, "Sweden"), denmark))
        self.assertIsNone(build.hide_reason(row(["SE", "DK"], "Sweden and Denmark"), denmark))


class StayTests(unittest.TestCase):
    def fits(self, place, countries, destination):
        stay = build.parse_stay(f"{place}, May 2027")
        return build.stay_destination_fits(row(countries, destination), stay)

    def test_stay_with_countries(self):
        self.assertTrue(self.fits("Heidelberg, Germany", ["europe"], "Europe"))
        self.assertTrue(self.fits("Heidelberg, Germany", ["DE"], "EMBL"))
        self.assertFalse(self.fits("Heidelberg, Germany", ["FR"], "France"))
        self.assertTrue(self.fits("Boston, USA", ["US"], "Chicago labs"))         # the same country
        self.assertTrue(self.fits("Boston", ["US"], "Boston area labs"))          # the same words
        self.assertFalse(self.fits("Boston", ["US"], "USA"))                      # Boston alone names no country
        self.assertTrue(self.fits("Boston", ["worldwide"], "Any country"))
        self.assertTrue(self.fits("Riga, Latvia", ["europe", "IL"], "EMBC member states"))

    def test_stay_region(self):
        self.assertEqual(build.parse_stay("Riga, Latvia, May 2027")["region"], "Europe")


class ValidateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "data").mkdir()

    def record(self, program, **extra):
        return {"foundation": "Example Foundation", "program": program, "category": "Research stay abroad",
                "deadline": None, "deadline_note": "None.", "amount_text": "DKK 5,000.", "amount_max_dkk": 5000,
                "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
                "research_field": "Biochemistry", "description": "Visits.", "link": "https://example.org/",
                "source_verified": True, **extra}

    def write(self, name, records):
        (self.root / "data" / name).write_text(json.dumps(records), encoding="utf-8")

    def test_errors_for_the_field(self):
        self.write("a.json", [self.record("One", countries=["JP"]), self.record("Two", countries=["UK", "us"]),
                              self.record("Three", countries="JP")])
        errors, warnings = validate.validate(self.root)
        self.assertEqual(errors, ['a.json[1].countries: "UK" is not a country code. Use "GB" for the United Kingdom',
                                  'a.json[1].countries: "us" must be in capital letters. Use "US"',
                                  'a.json[2].countries: must be a list, such as ["US"] or ["worldwide"]'])
        self.assertEqual(warnings, [])
        self.assertIn("countries", validate.OPTIONAL_FIELDS)

    def test_warning_for_listings_without_the_field(self):
        self.write("a.json", [self.record("One"), self.record("Two"), self.record("Three", countries=["JP"])])
        self.write("b.json", [self.record("Four")])
        errors, warnings = validate.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, ["3 listings have no countries field: data/a.json (2), data/b.json (1). build.py "
                                    "finds their countries in the destination text. The next scan adds the field."])
        self.write("a.json", [self.record("One", countries=["JP"])])
        self.assertIn("1 listing has no countries field: data/b.json (1). build.py finds its countries",
                      validate.validate(self.root)[1][0])

    def test_destinations_setting(self):
        check = lambda value: validate._value_problem("Destinations", value) or []
        for value in ("worldwide", "Germany, Europe", "Bosnia and Herzegovina", "Nordic countries", "USA/Canada",
                      "Latin America; Africa", "any country"):
            self.assertEqual(check(value), [], value)
        self.assertEqual(check("Narnia"), ["Destinations has 'Narnia'. The scripts do not know this place, so they show "
                                           "grants for all destinations. Use country names, such as Germany, areas, "
                                           "such as Europe, or 'worldwide'."])
        self.assertIn("so they ignore it", check("Germany, Narnia")[0])
        self.assertIn("together with Germany", check("worldwide, Germany"))


class ScanInstructionTests(unittest.TestCase):
    def test_schema_example_has_every_field(self):
        text = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        example = json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))
        self.assertEqual(set(example), set(validate.REQUIRED_FIELDS) | set(validate.OPTIONAL_FIELDS))
        self.assertEqual(c.problems(example["countries"]), [])


if __name__ == "__main__":
    unittest.main()
