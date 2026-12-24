# My Sky route list

Which airline flight goes where, found by the flight number that each aircraft sends by radio.

**[Open the list](https://github.com/darshan64-bit/my-sky-routes/tree/data/routes)**

The list is in the branch `data`, not in the folders above. It changes every day, and that branch only keeps the newest
version, so the repository stays small.

The list is made for small computers like a Raspberry Pi. There is one small file for each airline, so a program
only fetches the few kilobytes it needs and does not have to save anything.

## How to use it

Take the first three letters of the flight number. Flight `BAW117` is in `routes/BAW.tsv`, in the branch `data`:

https://raw.githubusercontent.com/darshan64-bit/my-sky-routes/data/routes/BAW.tsv

Each file has two tables with an empty line between them. Tabs separate the columns.

```
airport	iata	latitude	longitude	country	city	name
EGLL	LHR	51.4706	-0.4619	GB	London	London Heathrow Airport
KJFK	JFK	40.6394	-73.7793	US	New York	John F. Kennedy International Airport

flight	from	to	days	last	listed
BAW117	EGLL	KJFK	61	2026-12-23	1
```

| Column | What it is |
|---|---|
| `airport`, `from`, `to` | The ICAO code of an airport, or another code if it has none |
| `iata` | The code on the ticket. Empty when there is none |
| `country` | Two letters, from ISO 3166 |
| `flight` | The flight number as the aircraft sends it, without zeros in front of the number: `BAW0117` is `BAW117` |
| `days` | On how many days the flight was really seen on this route. 0 means never |
| `last` | The last of these days (UTC). Empty when it was never seen |
| `listed` | 1 when volunteers have written down this route for the flight. Such an entry can be old |

- A flight can have several lines: a trip with stops, or a number that is used for more than one route. Compare them
  with the position and the direction of the aircraft, and leave out what does not fit.
- `airlines/B.tsv` has the names of all airlines whose code begins with B.
- If there is no such file, or no line for a flight, its route is not known.
- The files change once a day, so please keep an answer for some hours instead of asking again.

## Where it comes from

Every day GitHub runs [update.py](update.py). It puts these sources together:

- **What really flew:** [overhead-routes](https://github.com/GumDropSoftware/overhead-routes) by Gumdrop Software,
  made from the flight history of [adsb.lol](https://adsb.lol). It has the last 7 days. This list remembers them for
  10 weeks, and drops a route when the flight has got a new one.
- **What volunteers wrote down:** the [standing data](https://github.com/vradarserver/standing-data) of Virtual Radar
  Server. The names of the airlines and most cities are from there too.
- **Airports:** [OurAirports](https://ourairports.com/data/).

There are no aircraft, no persons and no positions of flights in this list, and nothing in it comes from a receiver of
ours.

Routes can be wrong or old. Do not use this list for navigation or safety.

## Licence

- **The list:** [Open Database License (ODbL) 1.0](LICENSE), like its first source. If you use it, please name the
  sources, for example: "Contains information from adsb.lol, overhead-routes and the standing data of Virtual Radar
  Server, which is made available here under the Open Database License (ODbL)."
- **The program and the workflow:** [MIT](https://opensource.org/license/mit), Copyright (c) 2026 darshan64-bit

The standing data is free of rights (CC0), and OurAirports is in the public domain.

Made for [My Sky](https://github.com/darshan64-bit/my-sky), a website for your own ADS-B receiver.
