# Weather-aware truck routing

A driver enters an origin, destination, departure time and load weight. The app finds three road routes, checks the forecast at each checkpoint for the time the truck gets there, scores the risk, and recommends a route. The map shows every route and a weather heatmap for the 48 hours after departure.

React, TypeScript and MapLibre in front; Django REST Framework behind. No database, API keys or paid services.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node 22 or newer.

```sh
cd frontend && npm install && npm run build
cd ../backend && DEBUG=1 uv run python manage.py runserver 8010
```

Open http://localhost:8010. For frontend work, keep Django running, run `npm run dev` in `frontend`, and open http://localhost:5173.

Tests make no network calls:

```sh
cd backend && DEBUG=1 uv run python manage.py test
cd frontend && npm test
```

To deploy, import the repository in Vercel. `vercel.json` builds the frontend and sends `/api` to Django, so there is nothing to configure. On another host, set `ALLOWED_HOSTS` and run `gunicorn config.wsgi` in `backend`; Django also serves the built frontend.

## How a trip is planned

`backend/routing/planner.py` runs these steps in order:

1. **Routes.** `services/routes.py` asks OSRM for alternatives. Long trips often return fewer than three, so the app also routes through points beside the trip. It drops a result that shares over 75% of its road with another route or takes over 1.6 times as long as the fastest.
2. **Checkpoints.** `core/checkpoints.py` places one every 10, 25 or 50 miles, plus the destination, and works out the arrival time from the speed on each piece of road.
3. **Weather.** `services/weather.py` reads the Open-Meteo hourly forecast at each checkpoint's arrival time.
4. **Risk.** `core/risk.py` applies the wind, rain and snow bands and the load rules. The worst of the three sets the level.
5. **Recommendation.** `core/recommend.py` ranks the routes by fewest No Travel miles, then Severe miles, High miles, average risk and driving time.

The code in `core/` is plain Python with no Django or network access, so the rules are easy to test.

## Heatmap

The server lays a grid over a corridor around the routes and sends one severity number per square for each of the 49 hours. The browser blends between squares and between hours and paints one image on the map. All hours arrive with the plan, so moving the slider downloads nothing.

It does not use MapLibre's built-in heatmap layer, which shows how many points are close together rather than how bad the weather is.

## Choices where the brief was open

- A value on a shared band edge takes the higher risk: 25 mph is Moderate.
- The road between two checkpoints takes the worse risk of the two.
- No Travel miles rank ahead of Severe miles. If every route has No Travel conditions, the app says not to leave.
- Loads of exactly 30,000 or 40,000 lb do not trigger the "over" rules.
- Wind is sustained wind, not gusts.
- The slider starts at departure, not at the current time.

## Limits

- OSRM's public server uses a car profile. The app caps speed at 65 mph, but it does not know bridge heights, weight limits or truck bans.
- Driving is continuous. Rest breaks, hours-of-service rules and traffic are not included, so later arrival times on long trips are optimistic.
- Nearby checkpoints share a weather lookup. Trips with many checkpoints use larger shared areas, to stay within the free forecast limit of 600 lookups a minute. Several new long trips in one minute can still reach it; the app then asks the driver to wait.
- Departures can be up to 10 days ahead.

## Data

Routes from [OSRM](https://project-osrm.org/), forecasts from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), place search from [Photon](https://photon.komoot.io/), and map tiles from [OpenFreeMap](https://openfreemap.org/), all using © OpenStreetMap data where they show roads or places.
