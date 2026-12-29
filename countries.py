"""Countries and regions for the destinations of the listings.

The research agents write the field "countries" in each listing: a list of ISO 3166-1 alpha-2 codes in
capital letters, such as ["US"] or ["DE", "FR"], or one of the area words "worldwide" and "europe".
The main country comes first. build.py maps the list to one region for the dashboard (region_of()) and
compares it with the settings (overlap()). validate.py checks the list (problems()).

parse() finds countries in free text. build.py uses it for listings without "countries" (data from an
older scan), for the Destinations setting and for the place of the planned stay.

This module uses only the Python standard library. It reads and writes no files.
"""
from __future__ import annotations

from functools import lru_cache
import json
import re

WORLDWIDE, EUROPE = "worldwide", "europe"
AREAS = (WORLDWIDE, EUROPE)
MAX_VALUES = 30

# The region of each country code. Territories go to the region where they are, except the Nordic and
# British territories in Europe and the territories next to the USA and Canada. XK (Kosovo) is not an
# official ISO code, but it is in common use.
_REGION_CODES = {
    "Denmark": "DK",
    "Nordic countries": "AX FI FO GL IS NO SE SJ",
    "United Kingdom": "GB GG GI IM JE",
    "Germany": "DE",
    "France": "FR",
    "Switzerland": "CH",
    "Europe": "AD AL AT BA BE BG BY CY CZ EE ES GR HR HU IE IT LI LT LU LV MC MD ME MK MT NL PL PT RO RS RU SI "
              "SK SM TR UA VA XK",
    "USA/Canada": "BM CA PM US",
    "Latin America": "AG AI AR AW BB BL BO BQ BR BS BZ CL CO CR CU CW DM DO EC FK GD GF GP GT GY HN HT JM KN KY "
                     "LC MF MQ MS MX NI PA PE PR PY SR SV SX TC TT UY VC VE VG VI",
    "Japan": "JP",
    "China": "CN HK MO",
    "Other Asia/Middle East": "AE AF AM AZ BD BH BN BT GE ID IL IN IQ IR JO KG KH KP KR KW KZ LA LB LK MM MN MV "
                              "MY NP OM PH PK PS QA SA SG SY TH TJ TL TM TW UZ VN YE",
    "Africa": "AO BF BI BJ BW CD CF CG CI CM CV DJ DZ EG EH ER ET GA GH GM GN GQ GW IO KE KM LR LS LY MA MG ML MR "
              "MU MW MZ NA NE NG RE RW SC SD SH SL SN SO SS ST SZ TD TG TN TZ UG YT ZA ZM ZW",
    "Australia/NZ": "AS AU CC CK CX FJ FM GU KI MH MP NC NF NR NU NZ PF PG PN PW SB TK TO TV UM VU WF WS",
    "Antarctica": "AQ BV GS HM TF",
}
REGION = {code: name for name, codes in _REGION_CODES.items() for code in codes.split()}
# All region names: Worldwide first, Unspecified (no known place) last.
REGION_NAMES = ("Worldwide", *_REGION_CODES, "Unspecified")
# The regions in Europe. The area word "europe" covers every country in them.
EUROPEAN_REGIONS = ("Denmark", "Nordic countries", "United Kingdom", "Germany", "France", "Switzerland", "Europe")
EUROPEAN_CODES = frozenset(c for c, r in REGION.items() if r in EUROPEAN_REGIONS)

# English names of each country, in small letters, separated by "|". parse() finds them in free text.
# Names with "saint" also match "st" and "st.". A space also matches a hyphen. GE (Georgia) has no name
# here, because Georgia is also a US state.
_COUNTRY_NAMES = """
AD andorra
AE united arab emirates|uae
AF afghanistan
AG antigua and barbuda|antigua|barbuda
AI anguilla
AL albania
AM armenia
AO angola
AQ antarctica
AR argentina
AS american samoa
AT austria
AU australia|new south wales|queensland|tasmania
AW aruba
AX åland islands|åland|aland islands|aland
AZ azerbaijan
BA bosnia and herzegovina|bosnia herzegovina|bosnia|herzegovina
BB barbados
BD bangladesh
BE belgium
BF burkina faso
BG bulgaria
BH bahrain
BI burundi
BJ benin
BL saint barthélemy|saint barthelemy
BM bermuda
BN brunei darussalam|brunei
BO bolivia
BQ caribbean netherlands|bonaire|sint eustatius
BR brazil
BS bahamas
BT bhutan
BV bouvet island
BW botswana
BY belarus
BZ belize
CA canada
CC cocos (keeling) islands|cocos islands|keeling islands
CD democratic republic of the congo|democratic republic of congo|dr congo|drc|congo kinshasa
CF central african republic
CG republic of the congo|congo brazzaville|congo
CH switzerland
CI côte d'ivoire|cote d'ivoire|ivory coast
CK cook islands
CL chile
CM cameroon
CN china|people's republic of china|mainland china
CO colombia
CR costa rica
CU cuba
CV cabo verde|cape verde
CW curaçao|curacao
CX christmas island
CY cyprus
CZ czechia|czech republic
DE germany
DJ djibouti
DK denmark|zealand
DM dominica
DO dominican republic
DZ algeria
EC ecuador
EE estonia
EG egypt
EH western sahara
ER eritrea
ES spain
ET ethiopia
FI finland
FJ fiji
FK falkland islands|falklands
FM micronesia|federated states of micronesia
FO faroe islands|faroe|faroes|faeroe islands
FR france
GA gabon
GB united kingdom|uk|u.k.|great britain|britain|british|england|scotland|wales|northern ireland
GD grenada
GF french guiana
GG guernsey
GH ghana
GI gibraltar
GL greenland
GM gambia
GN guinea
GP guadeloupe
GQ equatorial guinea
GR greece
GS south georgia and the south sandwich islands|south georgia|south sandwich islands
GT guatemala
GU guam
GW guinea bissau
GY guyana
HK hong kong
HM heard island and mcdonald islands|heard island|mcdonald islands
HN honduras
HR croatia
HT haiti
HU hungary
ID indonesia
IE ireland|republic of ireland
IL israel
IM isle of man
IN india
IO british indian ocean territory|chagos islands
IQ iraq
IR iran
IS iceland
IT italy
JE jersey
JM jamaica
JO jordan
JP japan
KE kenya
KG kyrgyzstan|kyrgyz republic
KH cambodia
KI kiribati
KM comoros
KN saint kitts and nevis|saint kitts|nevis
KP north korea|democratic people's republic of korea|dprk
KR south korea|republic of korea|korea
KW kuwait
KY cayman islands
KZ kazakhstan
LA laos|lao pdr|lao people's democratic republic
LB lebanon
LC saint lucia
LI liechtenstein
LK sri lanka
LR liberia
LS lesotho
LT lithuania
LU luxembourg
LV latvia
LY libya
MA morocco
MC monaco
MD moldova
ME montenegro
MF saint martin
MG madagascar
MH marshall islands
MK north macedonia|macedonia
ML mali
MM myanmar|burma
MN mongolia
MO macao|macau
MP northern mariana islands
MQ martinique
MR mauritania
MS montserrat
MT malta
MU mauritius
MV maldives
MW malawi
MX mexico
MY malaysia
MZ mozambique
NA namibia
NC new caledonia
NE niger
NF norfolk island
NG nigeria
NI nicaragua
NL netherlands|holland
NO norway
NP nepal
NR nauru
NU niue
NZ new zealand|newzealand
OM oman
PA panama
PE peru
PF french polynesia|tahiti
PG papua new guinea
PH philippines
PK pakistan
PL poland
PM saint pierre and miquelon|saint pierre|miquelon
PN pitcairn islands|pitcairn
PR puerto rico
PS palestine|state of palestine|palestinian territories|west bank|gaza
PT portugal
PW palau
PY paraguay
QA qatar
RE réunion|reunion island|la reunion
RO romania
RS serbia
RU russia|russian federation
RW rwanda
SA saudi arabia|saudi
SB solomon islands
SC seychelles
SD sudan
SE sweden
SG singapore
SH saint helena|ascension island|tristan da cunha
SI slovenia
SJ svalbard and jan mayen|svalbard|jan mayen
SK slovakia|slovak republic
SL sierra leone
SM san marino
SN senegal
SO somalia
SR suriname
SS south sudan
ST são tomé and príncipe|sao tome and principe|são tomé|sao tome|príncipe|principe
SV el salvador
SX sint maarten
SY syria|syrian arab republic
SZ eswatini|swaziland
TC turks and caicos islands|turks and caicos|caicos islands
TD chad
TF french southern territories|french southern and antarctic lands|kerguelen islands|kerguelen
TG togo
TH thailand
TJ tajikistan
TK tokelau
TL timor leste|east timor
TM turkmenistan
TN tunisia
TO tonga
TR turkey|türkiye|turkiye
TT trinidad and tobago|trinidad|tobago
TV tuvalu
TW taiwan
TZ tanzania
UA ukraine
UG uganda
UM united states minor outlying islands|us minor outlying islands
US united states|united states of america|usa|u.s.a.|u.s.|america|new england|district of columbia
UY uruguay
UZ uzbekistan
VA vatican city|vatican|holy see
VC saint vincent and the grenadines|saint vincent|grenadines
VE venezuela
VG british virgin islands
VI united states virgin islands|u.s. virgin islands|us virgin islands
VN vietnam|viet nam
VU vanuatu
WF wallis and futuna|wallis|futuna
WS samoa
XK kosovo
YE yemen
YT mayotte
ZA south africa
ZM zambia
ZW zimbabwe
"""
# States and provinces count as their country. Georgia is left out: it is also a country.
# "new england" and "district of columbia" are in the US line above.
_US_STATES = ("alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|hawaii|idaho|"
              "illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|"
              "mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|"
              "north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|"
              "south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming")
_CA_PROVINCES = ("ontario|quebec|québec|british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick|"
                 "newfoundland and labrador|newfoundland|labrador|prince edward island|northwest territories|"
                 "nunavut|yukon")
# Words for an area. "worldwide" and "europe" are values of the countries field. The other areas
# give their countries.
_AREA_WORDS = {
    WORLDWIDE: "worldwide|world wide|any country|all countries|internationally|abroad|anywhere|"
               "no nationality restriction|domestic and international|of your choice",
    EUROPE: "europe|european|eu|eea|efta|erasmus|cost countries|cost country|embo member|embo members|embc|febs|"
            "embl|ebsa|program countries|programme countries|program country|programme country",
}
_CARIBBEAN = "AG AI AW BB BL BQ BS CU CW DM DO GD GP HT JM KN KY LC MF MQ MS PR SX TC TT VC VG VI"
_CENTRAL_AMERICA = "BZ CR GT HN MX NI PA SV"
_SOUTH_AMERICA = "AR BO BR CL CO EC FK GF GY PE PY SR UY VE"
_AREA_COUNTRIES = {
    "nordic|nordics": "DK SE NO FI IS",
    "scandinavia|scandinavian countries": "DK SE NO",
    "baltic|baltics": "EE LV LT",
    # Cyprus and Turkey are left out: their region is Europe.
    "asia": _REGION_CODES["Other Asia/Middle East"] + " CN HK JP MO",
    "middle east": "AE BH EG IL IQ IR JO KW LB OM PS QA SA SY YE",
    "africa": _REGION_CODES["Africa"],
    "latin america": " ".join((_CENTRAL_AMERICA, _SOUTH_AMERICA, _CARIBBEAN)),
    "south america": _SOUTH_AMERICA,
    "central america": _CENTRAL_AMERICA,
    "caribbean": _CARIBBEAN,
    "north america": "US CA MX",
    "americas": " ".join(("US CA BM PM", _CENTRAL_AMERICA, _SOUTH_AMERICA, _CARIBBEAN)),
    "oceania": _REGION_CODES["Australia/NZ"],
}
# Cities count only if the text names no country or area. Cities with the same name in more than one
# country (Cambridge) are left out.
_CITIES = {
    "GB": "london|oxford|glasgow|hinxton",
    "DE": "heidelberg|hamburg",
    "ES": "barcelona",
    "FR": "grenoble",
    "IT": "rome",
}
# Common values in the countries field that are not ISO codes.
_ALIASES = {"UK": "GB", "EL": "GR", "EU": EUROPE}


def _key(text):
    """Return a name in the form of the tables: small letters, one space between words, straight quotes."""
    return re.sub(r"[\s\-‐–]+", " ", text.lower().replace("’", "'")).strip()


def _names(names):
    """Split 'a|b|c'. Add the forms with 'st' and 'st.' for names with 'saint'."""
    out = []
    for name in filter(None, (n.strip() for n in names.split("|"))):
        out.append(name)
        if name.startswith("saint "):
            out += ["st " + name[6:], "st. " + name[6:]]
    return out


def _table(pairs):
    table = {}
    for names, tokens in pairs:
        for name in _names(names):
            key = _key(name)
            if key in table and table[key] != tokens:
                raise ValueError(f"countries.py: the name {name!r} is in the tables twice")
            table[key] = tokens
    return table


def _places():
    """Return {name: tokens} for countries, states, provinces and areas."""
    pairs = [(line[3:], (line[:2],)) for line in _COUNTRY_NAMES.strip().splitlines()]
    pairs += [(_US_STATES, ("US",)), (_CA_PROVINCES, ("CA",))]
    pairs += [(words, (area,)) for area, words in _AREA_WORDS.items()]
    pairs += [(words, tuple(codes.split())) for words, codes in _AREA_COUNTRIES.items()]
    return _table(pairs)


PLACES = _places()
CITIES = _table((names, (code,)) for code, names in _CITIES.items())
# "US" only in capital letters, so the word "us" does not match.
_US = re.compile(r"(?<!\w)US(?!\w)")


def _pattern(key):
    """Return the regular expression for a name: a space also matches a hyphen, a quote also matches ’."""
    parts = []
    for char in key:
        parts.append(r"[\s\-‐–]+" if char == " " else "['’]" if char == "'" else re.escape(char))
    return "".join(parts)


@lru_cache(maxsize=None)
def _matcher(cities):
    """Return one regular expression for all names. Longer names come first, so they win."""
    names = sorted(CITIES if cities else PLACES, key=lambda k: (-len(k), k))
    return re.compile(r"(?<!\w)(?:" + "|".join(_pattern(k) for k in names) + r")(?!\w)", re.I)


def parse(text):
    """Return the countries and areas that a free text names, in the order of the text, without repeats.

    The result has ISO codes and the area words "worldwide" and "europe". Other areas, such as Asia or
    the Nordic countries, give their countries. Words such as "abroad" or "any country" give ["worldwide"].
    Cities count only if the text names no country or area. A text without a known place gives [].
    """
    if not isinstance(text, str) or not text.strip():
        return []
    found, spans = [], []
    for m in _matcher(False).finditer(text):
        # .get(): a letter can match without regard to case but give another small letter, such as "İ".
        found.append((m.start(), PLACES.get(_key(m.group()), ())))
        spans.append(m.span())
    for m in _US.finditer(text):
        if not any(a <= m.start() < b for a, b in spans):
            found.append((m.start(), ("US",)))
    if not any(tokens for _, tokens in found):
        found = [(m.start(), CITIES.get(_key(m.group()), ())) for m in _matcher(True).finditer(text)]
    out = []
    for _, tokens in sorted(found, key=lambda x: x[0]):
        out += [t for t in tokens if t not in out]
    return [WORLDWIDE] if WORLDWIDE in out else out


def tokens(value):
    """Return the usable values of a countries field: codes and area words, in order, without repeats.

    The check is lenient: letter case does not matter, and UK, EL and EU are read as GB, GR and europe.
    Other values are skipped. validate.py reports them. A value that is not a list gives [].
    """
    out = []
    for item in value if isinstance(value, list) else []:
        if not isinstance(item, str):
            continue
        word = item.strip()
        token = word.lower() if word.lower() in AREAS else _ALIASES.get(word.upper(), word.upper())
        if (token in AREAS or token in REGION) and token not in out:
            out.append(token)
    return [WORLDWIDE] if WORLDWIDE in out else out


def _show(item):
    """Return a value as JSON for a message: short, and safe to print."""
    try:
        item.encode("utf-8")
        shown = json.dumps(item, ensure_ascii=False)
    except UnicodeEncodeError:
        shown = json.dumps(item)
    return shown if len(shown) <= 40 else shown[:36] + '..."'


def _value_problem(item):
    """Return the problem with one value of a countries field, or None if the value is correct."""
    if not isinstance(item, str):
        return f"{json.dumps(item)} is not a text. Use a country code in quotes, such as \"DE\""
    if item in AREAS or item in REGION:
        return None
    word = item.strip()
    if word != item and (word in AREAS or word in REGION):
        return f"{_show(item)} has spaces. Use {_show(word)}"
    if word.upper() in _ALIASES:
        right = _ALIASES[word.upper()]
        what = {"GB": " for the United Kingdom", "GR": " for Greece"}.get(right, "")
        return f"{_show(item)} is not a country code. Use {_show(right)}{what}"
    if word.lower() in AREAS:
        return f"{_show(item)} must be in small letters. Use {_show(word.lower())}"
    if word.upper() in REGION:
        return f"{_show(item)} must be in capital letters. Use {_show(word.upper())}"
    found = parse(word)
    if found and len(found) <= 3:
        return f"{_show(item)} is not a country code. Use " + " and ".join(_show(t) for t in found)
    return (f"{_show(item)} is not a country code. Use two capital letters (ISO 3166-1 alpha-2), "
            "such as \"DE\", or \"europe\" or \"worldwide\"")


def problems(value):
    """Return the problems with a countries field, one message each. [] if the field is correct.

    The field must be a list of 1 to MAX_VALUES values without repeats. Each value is an ISO 3166-1 alpha-2
    code in capital letters, "europe" or "worldwide". "worldwide" must be the only value.
    """
    if not isinstance(value, list):
        return ['must be a list, such as ["US"] or ["worldwide"]']
    if not value:
        return ['must not be empty. Use ["worldwide"] if the source gives no limit for the place']
    out = []
    if len(value) > MAX_VALUES:
        out.append(f'has {len(value)} values. Use at most {MAX_VALUES}. Use "europe" or "worldwide" for a large area')
    seen = []
    for item in value:
        problem = _value_problem(item)
        if problem and problem not in out:
            out.append(problem)
        if isinstance(item, str):
            if item in seen and f"{_show(item)} is in the list more than once" not in out:
                out.append(f"{_show(item)} is in the list more than once")
            seen.append(item)
    if WORLDWIDE in value and len(value) > 1:
        out.append('"worldwide" must be the only value')
    return out


def _region(token):
    if not isinstance(token, str):
        return None
    return "Europe" if token == EUROPE else "Worldwide" if token == WORLDWIDE else REGION.get(token)


def region_of(values):
    """Return the dashboard region for a list of codes and area words.

    No known value gives Unspecified. "worldwide" gives Worldwide. If all values are in one region, that
    region. If all values are in Europe: Nordic countries if more than half of the countries are Nordic
    (the area "europe" counts as all its countries), else Europe. Else the region of the first value.
    """
    values = [v for v in values if _region(v)] if isinstance(values, (list, tuple)) else []
    if not values:
        return "Unspecified"
    regions = [_region(v) for v in values]
    if "Worldwide" in regions:
        return "Worldwide"
    if len(set(regions)) == 1:
        return regions[0]
    if all(r in EUROPEAN_REGIONS for r in regions):
        size = [len(EUROPEAN_CODES) if v == EUROPE else 1 for v in values]
        nordic = sum(s for s, r in zip(size, regions) if r in ("Denmark", "Nordic countries"))
        return "Nordic countries" if 2 * nordic > sum(size) else "Europe"
    return regions[0]


def covers(area, value):
    """True if *area* is *value*, or an area that contains it ("worldwide" contains all, "europe" its countries)."""
    if area == WORLDWIDE or area == value:
        return True
    return area == EUROPE and value in EUROPEAN_CODES


def overlap(a, b):
    """True if the two lists share a place: the same value, or an area and a place in it."""
    return any(covers(x, y) or covers(y, x) for x in a for y in b)
