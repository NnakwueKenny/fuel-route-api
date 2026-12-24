# Fuel route API

**Plans the cheapest fuel stops for a drive across the USA.**

This is my assessment for the Backend Django Engineer role at Spotter.

Give it a start and a finish and it returns the drive, the cheapest places to stop for fuel on the way, and what the fuel will cost. There is also a page that shows the same answer on a map. The truck does 10 miles to the gallon and 500 miles on a full tank.

## Quick start

Python 3.12 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_fuel_data
python manage.py runserver
```

Then open http://localhost:8000 for the map, or call the API below.

`load_fuel_data` reads the two files in `data/` into SQLite. Restart the server if you run it again, because stations are kept in memory.

Run the tests with `python manage.py test`. They use stand-ins for the outside services, so they work offline.

## Using the API

```
GET http://localhost:8000/api/route/?start=Chicago, IL&finish=Dallas, TX
```

Import `postman_collection.json` into Postman for this and a few other requests. The answer looks like this, with the numbers made up and the lists cut short:

```json
{
  "start": {"name": "Chicago, IL", "latitude": 41.885847, "longitude": -87.618123},
  "finish": {"name": "Dallas, TX", "latitude": 32.790439, "longitude": -96.80439},
  "distance_miles": 950.9,
  "drive_hours": 14.8,
  "total_gallons": 95.09,
  "total_fuel_cost": 281.37,
  "fuel_stops": [
    {
      "mile": 285.3,
      "name": "QUIKTRIP #605",
      "address": "I-270, EXIT 33",
      "city": "Saint Louis",
      "state": "MO",
      "latitude": 38.642574,
      "longitude": -90.324189,
      "miles_from_road": 0.3,
      "price_per_gallon": 2.899,
      "gallons": 22.5,
      "cost": 65.23,
      "note": ""
    }
  ],
  "route": {"type": "LineString", "coordinates": [[-87.618123, 41.885847]]},
  "map_url": "http://localhost:8000/?start=Chicago%2C+IL&finish=Dallas%2C+TX"
}
```

`route` is GeoJSON. `map_url` opens the trip on the map.

When something is wrong you get `{"detail": "..."}` with a 400 (place not found in the USA), 422 (no road between the two) or 502 (routing or address service down).

## How the code is organised

It is one Django app in layers. Each layer has one job, and only talks to the ones below it.

```
config/                  settings and the top-level URLs
data/                    Spotter's price file and the list of US cities
trips/
  api/                   the JSON endpoint: URLs, view, serializers, error codes
  web/                   the map page: URL and view, showing the answer the API gives
  services/              the decisions, with no HTTP and no SQL
    trip_planner.py          runs the steps in order
    cached_trip_planner.py   remembers finished trips
    place_finder.py          "Dallas, TX" to a point on the map
    station_finder.py        which stations are near the road
    fuel_optimiser.py        where to fill up, and how much to buy
    fuel_data_importer.py    cleans and loads the two data files
  repositories/          every database query: cities and stations
  clients/               every outside call: OSRM and Nominatim
  domain/                plain Python objects and errors that all layers share
  dependencies.py        builds the services and passes in what each one needs
  models.py              the two database tables
  management/commands/   load_fuel_data
  templates/, static/    the map page's HTML, CSS and JavaScript
  tests/                 the same folders as above
```

The services are given their repositories and clients when they are created, so the tests can hand them stand-ins, and swapping OSRM for another routing service means one new client and one changed line in `dependencies.py`.

## What happens to a request

1. **The view** (`api/views.py`) checks that a start and a finish were sent, and asks the planner for the trip.
2. **The cached planner** returns the answer straight away if it has planned this trip before.
3. **The place finder** looks up each place in our own `City` table. Anything that isn't a city and state, such as a street address, goes to Nominatim, limited to the USA.
4. **The OSRM client** makes the one routing call. It returns the distance, the time and the full line of the road.
5. **The station finder** walks along the line a mile at a time and keeps every station within 10 miles of it, along with the mile it sits at.
6. **The fuel optimiser** goes through those stations in order, keeping track of the least it can cost to be at each point with each amount of fuel in the tank. The cheapest way to reach the finish tells us which stops to make and how much to buy.
7. **The serializer** (`api/serializers.py`) turns the finished trip into JSON.

A trip between two cities makes one call to an outside service. Each street address adds one, so the most is three. A repeated trip makes none.

On a test line of 38,000 points from New York to Los Angeles, our own work takes around 100 ms on top of the routing call. The first request after a start takes about as long again, to load the stations. A repeat takes a few milliseconds.

## Choices worth knowing about

**Stations are placed at the centre of their town.** The price file has no coordinates, and most addresses are motorway exits, which address lookups handle badly. Looking up 6,626 stations would also mean thousands of API calls. Matching the town to a free list of US cities places 6,615 of them with none. A station can be a few miles from where we draw it, which is why the search goes 10 miles either side of the road.

**A stop has to be worth making.** Going purely by price, a test route from New York to Los Angeles came out at 16 stops, one of them for less than a gallon. So a stop only counts if it saves at least $5. That halved the stops and added about $4 to an $845 trip. The $5 is only used to choose, it is never in the total. Set `COST_OF_STOPPING = 0` for the lowest possible cost.

**The tank is empty at the start and at the finish.** The first fill-up is within 25 miles of the start, and it pays for the first mile too. The total is therefore the fuel for the whole drive, and a short trip doesn't look free.

**Gaps in the price file are filled in, and marked.** The file has no stations near Houston and only seven towns in California, all in the south. If there is nowhere to start from, or a gap is longer than a full tank, the plan includes a stop priced from the nearest station on file. Its `note` says which station and how far away it is.

**Repeated stations keep their lowest price.** Some stations are listed several times at different prices, with nothing to say which is current.

**Canadian stations are left out**, as the brief is about the USA.

The numbers behind these are at the bottom of `config/settings.py`.

## Important limitations

- Stations are drawn at the centre of their town, so distances from the road are approximate.
- The detour from the road to a station is not counted, in miles or in cost.
- The public OSRM server is shared by everyone and allows one request a second.
- The cache lives in the server process, so a restart empties it.

## What I would do next

- Look up exact station positions once, store them, and then count the detour to each one.
- Run our own OSRM server.
- Use Redis for the cache, so that it survives a restart and is shared between processes.

## Data and libraries

- Fuel prices: `fuel-prices-for-be-assessment.csv`, supplied with the exercise.
- Cities: [kelvins/US-Cities-Database](https://github.com/kelvins/US-Cities-Database), MIT licence.
- Routes and map: [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
- [Leaflet](https://leafletjs.com/) and the [Overpass](https://overpassfont.org/) typeface are included in `trips/static/vendor` with their licences.
