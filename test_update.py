# SPDX-License-Identifier: MIT
"""Tests of update.py with made-up flights. They need no network: python3 test_update.py"""
import contextlib
import io
import sys
import tarfile
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import update

AIRPORTS = """\
LHR\tEGLL\tL\t51.4706\t-0.461941\tLondon Heathrow Airport\tLondon\tGB\t83\t1
JFK\tKJFK\tL\t40.639447\t-73.779317\tJohn F. Kennedy International Airport\tNew York\tUS\t13\t1
CDG\tLFPG\tL\t49.012798\t2.55\tCharles de Gaulle International Airport\tParis (Roissy-en-France, Val-d'Oise)\tFR\t392\t1
FRA\tEDDF\tL\t50.033333\t8.570556\tFrankfurt Airport\tFrankfurt am Main\tDE\t364\t1
TAS\tUZTT\tL\t41.257861\t69.281194\tTashkent Airport\tTashkent\tUZ\t1417\t1
\tXX-0001\tS\t95\t0\tNowhere\t\tXX\t0\t0
\tZZOL\tM\t10\t10\tOld Field\tTown\tZZ\t0\t0
TWN\tZZNE\tL\t10.3\t10.3\tNew Airport\tTown\tZZ\t0\t1
\tZZFA\tM\t10\t10\tFar Field\tFar\tZZ\t0\t0
FAR\tZZGO\tL\t12\t10\tFar Airport\tFar\tZZ\t0\t1
"""
STANDING_AIRPORTS = """\
Code,Name,ICAO,IATA,Location,CountryISO2,Latitude,Longitude,AltitudeFeet
LFPG,Paris Charles de Gaulle Airport,LFPG,CDG,Paris,FR,49.0,2.5,392
EDDF,Frankfurt-am-Main Airport,EDDF,FRA,Frankfurt-am-Main,DE,50.0,8.5,364
UTTT,Tashkent Airport,UTTT,TAS,Tashkent,UZ,41.25,69.28,1417
ZZOL,Town Airport,ZZOL,TWN,Town,ZZ,10,10,0
ZZFA,Far Airport,ZZFA,FAR,Far,ZZ,10,10,0
ZZZA,"Old, but ""good"" Airport",ZZZA,,"Somewhere,",GB,10,20,0
"""
AIRLINES = """\
Code,Name,ICAO,IATA,PositioningFlightPattern,CharterFlightPattern
ABC,Alpha  Air,ABC,A1,,
1X,No Code,,1X,,
XYZ,Xylo\tAir,XYZ,,,
"""


def archive(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, text in files.items():
            entry = tarfile.TarInfo("folder-main/" + name)
            entry.size = len(text.encode())
            tar.addfile(entry, io.BytesIO(text.encode()))


class Update(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.list = self.home / "list"
        update.FLOWN = f"file://{self.home}/{{}}.tar.gz"
        update.LISTED = f"file://{self.home}/listed.tar.gz"
        update.AT_LEAST_FLOWN = update.AT_LEAST_LISTED = 1
        self.listed("ABC1,ABC,1,ABC,EGLL-KJFK")

    def flown(self, version, *rows):
        text = "callsign,origin,destination,days_seen,last_seen,takeoff_utc\n" + "\n".join(rows) + "\n"
        archive(self.home / f"{version}.tar.gz", {"routes/A/ABC.csv": text, "airports.tsv": AIRPORTS, "code.py": "x"})

    def listed(self, *rows, **more):
        text = "\ufeffCallsign,Code,Number,AirlineCode,AirportCodes\n" + "\n".join(rows) + "\n"
        archive(self.home / "listed.tar.gz", {
            "routes/schema-01/A/ABC-all.csv": text, "airports/schema-01/L/LF.csv": "\ufeff" + STANDING_AIRPORTS,
            "airlines/schema-01/airlines.csv": "\ufeff" + AIRLINES, "README.md": "x", **more})

    def run_update(self, *versions):
        """Runs the whole program: what it printed."""
        said = io.StringIO()
        sys.argv = ["update.py", str(self.list), *versions]
        with contextlib.redirect_stdout(said):
            update.main()
        return said.getvalue()

    def refused(self, *versions):
        before = {path: path.read_bytes() for path in self.list.rglob("*.tsv")}
        with self.assertRaises(SystemExit) as stop:
            self.run_update(*versions)
        self.assertTrue(str(stop.exception).startswith("Not updated"), stop.exception)
        self.assertEqual({path: path.read_bytes() for path in self.list.rglob("*.tsv")}, before)
        return str(stop.exception)

    def flights(self, airline="ABC"):
        return (self.list / "routes" / f"{airline}.tsv").read_text(encoding="utf-8").split("\n\n")[1].splitlines()[1:]

    def test_the_file(self):
        self.flown("a", "ABC1,EGLL,KJFK,5,2026-01-07,10:00", "ABC22A,LFPG,EDDF,1,2026-01-03,10:00")
        self.listed("ABC1,ABC,1,ABC,EGLL-KJFK", "ABC3,ABC,3,ABC,ZZZA-LFPG-ZZZA")
        self.assertEqual(self.run_update("a"), "Until 2026-01-07: 4 legs of 1 airlines, 2 of them seen in the air\n")
        self.assertEqual((self.list / "routes/ABC.tsv").read_text(encoding="utf-8"), "\n".join((
            "airport\tiata\tlatitude\tlongitude\tcountry\tcity\tname",
            "EDDF\tFRA\t50.0333\t8.5706\tDE\tFrankfurt\tFrankfurt Airport",
            "EGLL\tLHR\t51.4706\t-0.4619\tGB\tLondon\tLondon Heathrow Airport",
            "KJFK\tJFK\t40.6394\t-73.7793\tUS\tNew York\tJohn F. Kennedy International Airport",
            "LFPG\tCDG\t49.0128\t2.5500\tFR\tParis\tCharles de Gaulle International Airport",
            'ZZZA\t\t10.0000\t20.0000\tGB\tSomewhere\tOld, but "good" Airport',
            "",
            "flight\tfrom\tto\tdays\tlast\tlisted",
            "ABC1\tEGLL\tKJFK\t5\t2026-01-07\t1",
            "ABC22A\tLFPG\tEDDF\t1\t2026-01-03\t0",
            "ABC3\tLFPG\tZZZA\t0\t\t1",
            "ABC3\tZZZA\tLFPG\t0\t\t1", "")))
        self.assertEqual((self.list / "airlines/A.tsv").read_text(), "airline\tiata\tname\nABC\tA1\tAlpha Air\n")
        self.assertEqual((self.list / "airlines/X.tsv").read_text(), "airline\tiata\tname\nXYZ\t\tXylo Air\n")

    def test_days_are_counted_once(self):
        self.flown("week1", "ABC1,EGLL,KJFK,7,2026-01-07,10:00", "ABC2,KJFK,EGLL,2,2026-01-05,10:00")
        self.flown("week2", "ABC1,EGLL,KJFK,6,2026-01-14,10:00", "ABC2,KJFK,EGLL,1,2026-01-08,10:00")
        self.flown("day1", "ABC1,EGLL,KJFK,6,2026-01-15,10:00", "ABC2,KJFK,EGLL,1,2026-01-08,10:00")
        self.flown("day2", "ABC1,EGLL,KJFK,6,2026-01-15,10:00", "ABC3,EGLL,LFPG,1,2026-01-16,10:00")
        self.flown("day5", "ABC1,EGLL,KJFK,7,2026-01-19,10:00")
        self.run_update("week1", "week2")
        self.assertEqual(self.flights(), ["ABC1\tEGLL\tKJFK\t13\t2026-01-14\t1", "ABC2\tKJFK\tEGLL\t3\t2026-01-08\t0"])
        for version, days, last in (("day1", 14, 15), ("day1", 14, 15), ("day2", 14, 15), ("day5", 17, 19)):
            self.run_update(version)
            self.assertEqual(self.flights()[:2], [f"ABC1\tEGLL\tKJFK\t{days}\t2026-01-{last}\t1",
                                                  "ABC2\tKJFK\tEGLL\t3\t2026-01-08\t0"])

    def test_forgotten_after_ten_weeks(self):
        self.flown("old", "ABC2,KJFK,EGLL,7,2026-01-01,10:00", "ABC3,EGLL,LFPG,1,2026-01-02,10:00")
        self.flown("new", "ABC1,EGLL,KJFK,1,2026-03-13,10:00")
        self.run_update("old", "new")
        self.assertEqual(self.flights(), ["ABC1\tEGLL\tKJFK\t1\t2026-03-13\t1", "ABC3\tEGLL\tLFPG\t1\t2026-01-02\t0"])

    def test_replaced_by_a_regular_route(self):
        self.listed("ABC1,ABC,1,ABC,EGLL-KJFK-LFPG", "ABC2,ABC,2,ABC,EGLL-KJFK")
        self.flown("old", "ABC1,EGLL,KJFK,7,2026-01-07,10:00", "ABC1,KJFK,LFPG,7,2026-01-07,10:00",
                   "ABC2,EGLL,KJFK,7,2026-01-07,10:00")
        self.flown("new", "ABC1,EGLL,EDDF,3,2026-01-14,10:00", "ABC2,EGLL,EDDF,2,2026-01-14,10:00")
        self.run_update("old", "new")
        self.assertEqual(self.flights(), [
            "ABC1\tEGLL\tEDDF\t3\t2026-01-14\t0",       # new and regular: EGLL-KJFK is gone, also from the standing data
            "ABC1\tKJFK\tLFPG\t7\t2026-01-07\t1",       # another part of the trip
            "ABC2\tEGLL\tEDDF\t2\t2026-01-14\t0",       # perhaps only a diversion: both stay
            "ABC2\tEGLL\tKJFK\t7\t2026-01-07\t1"])

    def test_two_routes_in_the_same_week(self):
        self.flown("a", "ABC1,EGLL,KJFK,3,2026-01-06,10:00", "ABC1,EGLL,LFPG,4,2026-01-07,10:00")
        self.run_update("a")
        self.assertEqual(self.flights(), ["ABC1\tEGLL\tKJFK\t3\t2026-01-06\t1", "ABC1\tEGLL\tLFPG\t4\t2026-01-07\t0"])

    def test_old_airport_code(self):
        self.listed("ABC1,ABC,1,ABC,EGLL-UTTT", "ABC2,ABC,2,ABC,UTTT-UZTT")
        self.flown("a", "ABC1,EGLL,UZTT,1,2026-01-07,10:00")
        self.run_update("a")
        self.assertEqual(self.flights(), ["ABC1\tEGLL\tUZTT\t1\t2026-01-07\t1"])

    def test_an_airport_that_moved(self):
        self.listed("ABC1,ABC,1,ABC,EGLL-ZZOL", "ABC2,ABC,2,ABC,EGLL-ZZFA")
        self.flown("a", "ABC3,EGLL,ZZOL,1,2026-01-07,10:00")
        self.run_update("a")
        self.assertEqual(self.flights(), [
            "ABC1\tEGLL\tZZNE\t0\t\t1",               # the new airport has the three letters of the old one
            "ABC2\tEGLL\tZZFA\t0\t\t1",               # the other one is too far away
            "ABC3\tEGLL\tZZOL\t1\t2026-01-07\t0"])     # really seen there

    def test_nonsense_is_left_out(self):
        self.flown("a", "ABC1,EGLL,KJFK,1,2026-01-07,10:00", "ABC2,EGLL,KJFK,8,2026-01-07,", "ABC3,EGLL,KJFK,,2026-01-07,",
                   "ABC4,EGLL,KJFK,12,2026-01-07,", "ABC4,EGLL,KJFK,1,yesterday,", "ABC5,EGLL,EGLL,1,2026-01-07,",
                   "ABC6,EGLL,XX-0001,1,2026-01-07,",
                   "ABC7,EGLL,QQQQ,1,2026-01-07,", "ABC0008,EGLL,KJFK,1,2026-01-07,", "abc9,EGLL,KJFK,1,2026-01-07,",
                   "ABC9", "")
        self.listed("ABC1,ABC,1,ABC,EGLL-KJFK", "ABC2,ABC,2,ABC,EGLL", "ABC3,ABC,3,ABC,", "ABC4,ABC,4,ABC,EGLL-EGLL",
                    "ABC5,ABC,5,ABC,EGLL-QQQQ", "../ABC6,ABC,6,ABC,EGLL-KJFK", "ABC7", **{"routes/schema-01/../../x.csv": "x"})
        self.run_update("a")
        self.assertEqual(self.flights(), ["ABC1\tEGLL\tKJFK\t1\t2026-01-07\t1"])
        files = sorted(path.name for path in self.list.rglob("*") if path.is_file())
        self.assertEqual(files, ["A.tsv", "ABC.tsv", "X.tsv"])

    def test_names(self):
        self.assertEqual(update.clean("  A\tB\u2028C\x1b[1m\u202e  D, "), "A B C[1m D")
        self.assertEqual(len(update.clean("x" * 500)), 80)
        for impossible in (("1", "x"), ("91", "0"), ("0", "0"), ("nan", "1"), ("1", "181")):
            self.assertIsNone(update.place(*impossible))
        self.assertEqual(update.place("-33.94609", "151.177"), ("-33.9461", "151.1770"))

    def test_stops_when_a_source_looks_wrong(self):
        self.flown("a", *(f"ABC{n},EGLL,KJFK,1,2026-01-07,10:00" for n in range(1, 40)))
        self.run_update("a")
        self.flown("older", "ABC1,EGLL,KJFK,1,2026-01-06,10:00")
        self.assertIn("already knows 2026-01-07", self.refused("older"))
        self.flown("later", "ABC1,EGLL,LFPG,1,2026-07-07,10:00")
        self.assertIn("before there were 39", self.refused("later"))
        update.AT_LEAST_FLOWN = 40
        self.assertIn("only 39 legs", self.refused("a"))
        update.AT_LEAST_FLOWN, update.AT_LEAST_LISTED = 1, 2
        self.assertIn("only 1 flights", self.refused("a"))
        update.MAX_SIZE, size = 10, update.MAX_SIZE
        self.addCleanup(setattr, update, "MAX_SIZE", size)
        self.assertIn("far too big", self.refused("a"))

    def test_the_newest_version_must_be_new(self):
        (self.home / "refs/heads").mkdir(parents=True)
        for age, fine in ((1, True), (20, False)):
            self.flown("refs/heads/main", f"ABC1,EGLL,KJFK,1,{date.today() - timedelta(age)},10:00")
            self.list = self.home / f"list{age}"
            if fine:
                self.assertIn("1 legs of 1 airlines", self.run_update())
            else:
                self.assertIn("the flown routes end on", self.refused())

    def test_only_changed_files_are_written(self):
        self.flown("a", "ABC1,EGLL,KJFK,1,2026-01-07,10:00")
        self.assertEqual(self.run_update("a"), "Until 2026-01-07: 1 legs of 1 airlines, 1 of them seen in the air\n")
        gone, same = self.list / "routes/OLD.tsv", self.list / "routes/ABC.tsv"
        gone.write_text(same.read_text().split(update.FLIGHT_HEADER)[0] + update.FLIGHT_HEADER + "\n")
        when = same.stat().st_mtime_ns
        self.run_update("a")
        self.assertFalse(gone.exists())
        self.assertEqual(same.stat().st_mtime_ns, when)


if __name__ == "__main__":
    unittest.main()
