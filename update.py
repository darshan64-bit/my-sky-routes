#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Builds the list: which airline flight goes where.

    python3 update.py FOLDER [VERSION ...]

FOLDER holds the list of the day before. The list is its own memory: a flight that was seen stays in it for 10 weeks,
while the source only has the last 7 days. VERSION is a commit of that source, the oldest first, to fill the memory.
Without one the newest version is taken.

It stops without changing anything if a source looks wrong. Needs only Python itself.
"""
import csv
import math
import re
import sys
import tarfile
import urllib.request
from datetime import date, timedelta
from pathlib import Path

# Where flights really went in the last 7 days, renewed every night (ODbL). Its airports are from OurAirports.
FLOWN = "https://codeload.github.com/GumDropSoftware/overhead-routes/tar.gz/{}"
FLOWN_FILES = re.compile(r"routes/[A-Z]/[A-Z]{3}\.csv|airports\.tsv")
# Which flight has which route, written down by volunteers (CC0). Nobody knows how old an entry is.
LISTED = "https://codeload.github.com/vradarserver/standing-data/tar.gz/refs/heads/main"
LISTED_FILES = re.compile(r"(routes|airports|airlines)/schema-01/([A-Z0-9]/)?[A-Za-z0-9-]+\.csv")

FLIGHT = re.compile(r"[A-Z]{3}([1-9][0-9A-Z]{0,3}|0[A-Z]{0,2})")     # airline and number, without zeros in front
AIRPORT = re.compile(r"[A-Z0-9-]{2,8}")
AIRLINE = re.compile(r"[A-Z]{3}")
DAYS = re.compile(r"[1-7]")
DAY = re.compile(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]")

REMEMBERED = 70             # days that a flight stays in the list after it was last seen
REGULAR = 3                 # a leg seen on so many of the last 7 days replaces an older one

MAX_SIZE = 100_000_000      # of the files taken from a source
AT_LEAST_FLOWN = 60_000     # legs in a complete version
AT_LEAST_LISTED = 400_000
AT_LEAST_KEPT = 0.9         # of the legs in the list before
MAX_AGE = 14                # days, of the newest version

AIRPORT_HEADER = "airport\tiata\tlatitude\tlongitude\tcountry\tcity\tname"
FLIGHT_HEADER = "flight\tfrom\tto\tdays\tlast\tlisted"
AIRLINE_HEADER = "airline\tiata\tname"

# Cities that the standing data has under an old name, with a mistake, or under the name of a suburb.
CITIES = {
    "EDDF": "Frankfurt", "LFLL": "Lyon", "OMDW": "Dubai", "RJCC": "Sapporo", "VAKS": "Keshod", "VANP": "Nagpur",
    "VAOZ": "Nashik", "VEBU": "Bilaspur", "VEDG": "Durgapur", "VEJR": "Jagdalpur", "VETZ": "Tezpur",
    "VIGG": "Dharamshala", "VIHX": "Halwara", "VIJR": "Jaisalmer", "VIND": "Noida", "VOBL": "Bengaluru",
    "VOBR": "Bidar", "VOBZ": "Vijayawada", "VOCI": "Kochi", "VOCP": "Kadapa", "VOGB": "Kalaburagi",
    "VOHB": "Hubballi", "VOKN": "Kannur", "VOML": "Mangaluru", "VOSR": "Sindhudurg", "VOTK": "Thoothukudi",
    "VOTR": "Tiruchirappalli", "VOTV": "Thiruvananthapuram", "VOWA": "Warangal", "ZLXY": "Xi'an",
}


def unpack(address, wanted):
    """The wanted files of an archive on GitHub: name -> text."""
    found, size = {}, 0
    request = urllib.request.Request(address, headers={"User-Agent": "my-sky-routes"})
    with urllib.request.urlopen(request, timeout=60) as reply, tarfile.open(fileobj=reply, mode="r|gz") as archive:
        for entry in archive:
            name = entry.name.partition("/")[2]         # without the folder that GitHub puts around everything
            if entry.isfile() and wanted.fullmatch(name):
                size += entry.size
                if size > MAX_SIZE:
                    raise SystemExit(f"Not updated: {address} is far too big")
                found[name] = archive.extractfile(entry).read().decode("utf-8-sig")
    return found


def clean(text):
    """A name in one line, without tabs and other signs that nobody can see."""
    return "".join(sign for sign in " ".join(text.split()) if sign.isprintable())[:80].strip(" ,")


def place(latitude, longitude):
    """Coordinates as text with 4 decimals, about 10 metres. None when they are impossible."""
    try:
        lat, lon = float(latitude), float(longitude)
    except ValueError:
        return None
    return (f"{lat:.4f}", f"{lon:.4f}") if abs(lat) <= 90 and abs(lon) <= 180 and (lat or lon) else None


def flown(version):
    """What one version of the first source says: leg -> (days it was seen on, the last of them), and the airports.

    A leg is (flight, from, to). An airport is (iata, latitude, longitude, country, city, name).
    """
    files = unpack(FLOWN.format(version), FLOWN_FILES)
    legs, airports = {}, {}
    for line in files.pop("airports.tsv", "").splitlines():
        field = line.split("\t")
        if len(field) > 7 and AIRPORT.fullmatch(field[1]) and place(*field[3:5]):
            city = clean(re.sub(r"\(.*", "", field[6]))
            airports[field[1]] = (clean(field[0]), *place(*field[3:5]), clean(field[7]), city, clean(field[5]))
    for text in files.values():
        for line in text.splitlines()[1:]:
            flight, start, end, days, last = (line.split(",") + [""] * 5)[:5]
            if (FLIGHT.fullmatch(flight) and start in airports and end in airports and start != end
                    and DAYS.fullmatch(days) and DAY.fullmatch(last)):
                legs[flight, start, end] = (int(days), last)
    if len(legs) < AT_LEAST_FLOWN:
        raise SystemExit(f"Not updated: only {len(legs)} legs in version {version} of the flown routes")
    return legs, airports


def listed():
    """What the standing data says: flight -> its airports in order, the airports, and airline -> (iata, name)."""
    routes, airports, airlines = {}, {}, {}
    for name, text in unpack(LISTED, LISTED_FILES).items():
        for row in csv.DictReader(text.splitlines()):
            if name.startswith("routes/"):
                stops = (row["AirportCodes"] or "").split("-")
                if FLIGHT.fullmatch(row["Callsign"]) and len(stops) > 1 and all(map(AIRPORT.fullmatch, stops)):
                    routes[row["Callsign"]] = stops
            elif name.startswith("airports/"):
                at = place(row["Latitude"], row["Longitude"])
                if AIRPORT.fullmatch(row["Code"]) and at:
                    airports[row["Code"]] = (clean(row["IATA"]), *at, clean(row["CountryISO2"]),
                                             clean(row["Location"]), clean(row["Name"]))
            elif AIRLINE.fullmatch(row["ICAO"]) and clean(row["Name"]):
                airlines[row["ICAO"]] = (clean(row["IATA"]), clean(row["Name"]))
    if len(routes) < AT_LEAST_LISTED:
        raise SystemExit(f"Not updated: only {len(routes)} flights in the standing data")
    return routes, airports, airlines


def merge_airports(ours, theirs):
    """The airports of both sources, and which code took the place of an old one in the standing data: old -> new.

    OurAirports has the better places and names, the standing data the better cities: Paris, not Roissy-en-France.
    """
    merged, renamed, by_iata = dict(theirs), {}, {airport[0]: code for code, airport in ours.items() if airport[0]}
    for code, airport in theirs.items():
        # The airport got a new code, or it gave its three letters to a new airport nearby. 0.6 degrees are about 60 km.
        now = by_iata.get(airport[0]) if code not in ours or not ours[code][0] else None
        if now and math.dist(*[[float(x) for x in a[1:3]] for a in (airport, ours[now])]) < 0.6:
            renamed[code] = now
    for code, airport in ours.items():
        city = theirs[code][4] if code in theirs else ""
        merged[code] = (*airport[:4], city or airport[4], airport[5])
    for code, city in CITIES.items():
        if code in merged:
            merged[code] = (*merged[code][:4], city, merged[code][5])
    return merged, renamed


def regular(legs):
    """The legs that a flight has flown regularly in the last 7 days: flight -> [(from, to)]."""
    found = {}
    for (flight, start, end), (days, _) in legs.items():
        if days >= REGULAR:
            found.setdefault(flight, []).append((start, end))
    return found


def replaced(leg, usual):
    """Whether the flight now goes from the same airport to another one, or comes to the same one from elsewhere."""
    flight, start, end = leg
    return any((a == start) != (b == end) for a, b in usual.get(flight, ()))


def remember(known, legs):
    """Add the legs of a version to the known ones, and forget those that are old or replaced.

    Both are: leg -> (on how many days it was seen, the last of them).
    """
    today = max(last for _, last in legs.values())
    before = max((last for _, last in known.values()), default="")
    if today < before:
        raise SystemExit(f"Not updated: the version ends on {today}, the list already knows {before}")
    new = (date.fromisoformat(today) - date.fromisoformat(before)).days if before else 7
    for leg, (days, last) in legs.items():
        if leg not in known:
            known[leg] = (days, last)
        elif last > before:
            known[leg] = (known[leg][0] + min(days, new), last)     # only the days the list has not counted yet
    oldest, usual = (date.fromisoformat(today) - timedelta(REMEMBERED)).isoformat(), regular(legs)
    for leg, (_, last) in list(known.items()):
        if last < oldest or (leg not in legs and replaced(leg, usual)):
            del known[leg]
    return today


def read_list(folder):
    """The list as it is: all legs, and those that were seen: leg -> (days, last)."""
    legs, seen = set(), {}
    for path in folder.glob("*.tsv"):
        flights = path.read_text(encoding="utf-8").split(FLIGHT_HEADER + "\n")[1]
        for line in flights.splitlines():
            *leg, days, last, _ = line.split("\t")
            legs.add(tuple(leg))
            if last:
                seen[tuple(leg)] = (int(days), last)
    return legs, seen


def write(folder, files):
    """Save the files that have changed, and remove those that are no longer there."""
    folder.mkdir(parents=True, exist_ok=True)
    for path in folder.glob("*.tsv"):
        if path.name not in files:
            path.unlink()
    for name, text in files.items():
        path = folder / name
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")


def main():
    folder, versions = Path(sys.argv[1]), sys.argv[2:]
    before, known = read_list(folder / "routes")
    for version in versions or ["refs/heads/main"]:
        legs, ours = flown(version)
        today = remember(known, legs)
    if not versions and today < (date.today() - timedelta(MAX_AGE)).isoformat():
        raise SystemExit(f"Not updated: the flown routes end on {today}")

    routes, theirs, airlines = listed()
    airports, renamed = merge_airports(ours, theirs)
    usual, noted = regular(legs), set()
    for flight, stops in routes.items():
        stops = [renamed.get(stop, stop) for stop in stops]
        noted.update(leg for leg in ((flight, a, b) for a, b in zip(stops, stops[1:]) if a != b)
                     if leg in known or not replaced(leg, usual))

    flights = {}
    for leg in sorted(known.keys() | noted):
        if leg[1] in airports and leg[2] in airports:
            flights.setdefault(leg[0][:3], []).append(leg)
    total = sum(map(len, flights.values()))
    if total < len(before) * AT_LEAST_KEPT:
        raise SystemExit(f"Not updated: only {total} legs, before there were {len(before)}")

    files = {}
    for airline, legs in flights.items():
        lines = [AIRPORT_HEADER]
        lines += ["\t".join((code, *airports[code])) for code in sorted({end for leg in legs for end in leg[1:]})]
        lines += ["", FLIGHT_HEADER]
        for leg in legs:
            days, last = known.get(leg, (0, ""))
            lines.append("\t".join((*leg, str(days), last, str(int(leg in noted)))))
        files[airline + ".tsv"] = "\n".join(lines) + "\n"
    write(folder / "routes", files)

    names = {}
    for code, (iata, name) in sorted(airlines.items()):
        names.setdefault(code[0] + ".tsv", [AIRLINE_HEADER]).append(f"{code}\t{iata}\t{name}")
    write(folder / "airlines", {name: "\n".join(lines) + "\n" for name, lines in names.items()})
    seen = sum(leg in known for legs in flights.values() for leg in legs)
    print(f"Until {today}: {total:,} legs of {len(files):,} airlines, {seen:,} of them seen in the air")


if __name__ == "__main__":
    main()
