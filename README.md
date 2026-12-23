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

## How it works

1. **Find the two places** (`places.py`). A city and state is looked up in our own table. Anything else, such as a street address, goes to Nominatim, limited to the USA.
2. **Get the drive** (`osrm.py`). One request to [OSRM](https://project-osrm.org/) returns the distance, the time and the full line of the road.
3. **Find stations near the road** (`stations.py`). We walk along the line a mile at a time and keep every station within 10 miles of it, along with the mile it sits at.
4. **Choose where to fill up** (`fuel.py`). We go through the stations in order, keeping track of the least it can cost to be at each point with each amount of fuel in the tank. The cheapest way to reach the finish tells us which stops to make and how much to buy.
5. **Remember the answer** (`planner.py`). The same trip asked for again comes from the cache.

A trip between two cities makes one call to an outside service. Each street address adds one, so the most is three. A repeated trip makes none.

On a test line of 38,000 points from New York to Los Angeles, this work takes around 100 ms on top of the routing call. The first request after a start takes about as long again, to load the stations. A repeat takes a few milliseconds.

## Repository map

- `trips/`: the app, with one module for each step above
- `trips/management/commands/load_fuel_data.py`: loads the cities and the prices
- `trips/templates/` and `trips/static/`: the map page
- `trips/tests/`: the tests, with `test_api.py` covering a whole trip
- `data/`: Spotter's price file and the list of US cities
- `config/`: Django settings and URLs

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
