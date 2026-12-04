# COMP 4330SEF — HK Transit Route & Fare Planner

HK Transit Route & Fare Planner is a Hong Kong public transport route-planning application built around OpenTripPlanner (OTP). It provides an interactive web interface for comparing candidate routes and their calculated fares, as well as planning trips through multiple attractions.

## 1. Project structure

1. `src/`: application and routing code.
   1. `app.py`: Streamlit web interface.
   2. `otp_query.py`: OTP GraphQL client with transit, bus, MTR, walking, and bicycle modes, plus a 60-second in-memory cache.
   3. `fares.py`: local bus/tram/ferry and MTR fare calculation.
   4. `geocoding.py` and `names.py`: English, Simplified Chinese, and Traditional Chinese place-name search and display.
   5. `realtime.py`: optional real-time MTR/KMB annotations with graceful fallback.
   6. `attraction_planner.py`: multi-attraction ordering and time-budget planning.
   7. `pois.csv`, `poi_details.json`, `travel_matrix.csv`, `leg_details.json`, and `leg_modes.csv`: prepared attraction and planning data.
   8. `poi_images/`: attraction images and image credits.
2. `data/`: attraction and MTR station/fare data.
3. `opt-hk/`: local OTP runtime, Hong Kong map, and GTFS feeds.
4. `requirements.txt`: Python dependencies.

## 2. Data and fare sources

This project uses CSV files and GTFS ZIP feeds.

### Attraction data

1. `data/attractions.csv` contains Hong Kong attraction candidates and coordinates.
2. The interface reads prepared attraction data from `src/pois.csv` and related JSON/CSV files for map markers, details, images, and planning calculations.
3. `src/travel_matrix.csv` stores prepared travel times. `src/leg_details.json` and `src/leg_modes.csv` store route-leg details and mode information.
4. The planner uses the travel-time matrix to determine an attraction order. When stored details for a route leg are unavailable, it can query OTP for public-transport route details.

### MTR data

1. `data/mtr/stations.csv` maps MTR station IDs, station codes, and English/Chinese station names.
2. `data/mtr/fares.csv` stores MTR Octopus adult station-pair fares.
3. `src/fares.py` maps OTP station codes to station IDs and looks up the corresponding station-pair fare. Consecutive MTR legs are grouped so an in-station transfer is not charged twice.

### Bus, tram, and ferry GTFS data

The feed is stored in `opt-hk/hk_gtfs.zip` and includes the following tables:

1. `routes.txt`: route IDs and short names.
2. `trips.txt`: trips and service IDs.
3. `stop_times.txt`: arrival/departure times and stop sequences.
4. `stops.txt`: stop IDs, names, and coordinates.
5. `calendar.txt`: service-day information.
6. `fare_attributes.txt`: fare prices and currency.
7. `fare_rules.txt`: route and stop-pair fare rules.

`src/fares.py` reads `routes.txt`, `fare_attributes.txt`, and `fare_rules.txt`. For a bus, tram, or ferry leg returned by OTP, the application removes feed prefixes such as `1:101119` and looks up the exact `(route_id, origin_stop_id, destination_stop_id)` fare. If no matching rule is found, the leg's fare is unknown. Walking and bicycle legs are free, and fares are calculated locally in HKD. Unknown fares are currently added to the total as zero, so the displayed total may be incomplete and fare-based sorting may be affected.

The MTR feed used by OTP is stored in `opt-hk/mtr_gtfs.zip`.

## 3. OTP runtime files and requirements

The main runtime files in `opt-hk/` are:

1. `otp-shaded-2.8.1.jar`: OTP 2.8.1 runtime.
2. `hong-kong-261031.osm.pbf`: Hong Kong OpenStreetMap extract.
3. `hk_gtfs.zip`: bus, tram, and ferry GTFS feed.
4. `mtr_gtfs.zip`: MTR GTFS feed.


For a fresh copy, obtain equivalent OTP 2.8.1, Hong Kong OSM, and GTFS inputs and place them in `opt-hk/` before building the graph.

Recommended requirements:

1. Java 21 or a compatible runtime supported by OTP 2.8.1.
2. Python 3.10 or later.
3. At least 4 GB of memory available to OTP.

## 4. Run the application

### Step 1: Start OTP

Open a PowerShell terminal in `opt-hk/`. Use a Java 21 or newer runtime. On the computer used to verify this project, Java 21 is bundled with Android Studio at the path below; change `$java` if your JDK is installed elsewhere.

```powershell
$java = "C:\Program Files\Android\Android Studio\jbr\bin\java.exe"
& $java -version
& $java -Xmx4G -jar otp-shaded-2.8.1.jar --build --serve --bindAddress 127.0.0.1 .
```

Keep this terminal open and wait for OTP to report that the server is running. The Python client expects:

```text
http://localhost:8080/otp/gtfs/v1
```

The application calculates transit fares locally from GTFS and MTR data, so it does not require OTP's native fare calculation.

### Step 2: Install Python dependencies

From the project root (`OTP_Query_Module`), use the project's virtual environment. If `.venv` does not exist yet, create it with an installed Python 3.10+ interpreter first.

```powershell
# Only if .venv does not exist and the Windows Python launcher is installed:
# py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If the `py` launcher is unavailable, create `.venv` with the full path to your installed Python 3.10+ executable.

### Step 3: Start Streamlit

From the project root, run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/app.py --server.port 8501
```

The interface normally opens at `http://localhost:8501`. If that port is already in use, replace `--server.port 8501` with `--server.port 8502` and open `http://localhost:8502`.

## 5. Current interface features

1. English, Simplified Chinese, and Traditional Chinese interface text.
2. Start/end place search using English and Chinese names.
3. Attraction markers with details, links, and local images.
4. Route modes: fastest public transport, bus + walking, MTR + walking, bicycle, and multi-attraction route planning.
5. Up to three deduplicated OTP itineraries for point-to-point queries, sorted by duration or calculated fare.
6. Per-leg fare breakdown for transit routes.
7. Optional live MTR/KMB arrival annotations when external services are available.
8. Attraction planning with selected waypoints, a total time budget, and per-attraction visit time.

The point-to-point planner queries OTP with a bounded search window and returns `None` or an error message when OTP is unavailable or no route is found.

## 6. Python API for algorithm code

The Streamlit interface is not required for the travel-time helper. From the `src` directory, or with `src` on `PYTHONPATH`:

```python
from otp_query import get_travel_time_minutes

minutes = get_travel_time_minutes(
    22.29282, 114.17152,
    22.28227, 114.15821,
    "2026-11-02", "08:30:00",
)
```

The function returns the first OTP itinerary duration in minutes, rounded to one decimal place, or `None` if OTP is unavailable or no route is found.

## 7. Troubleshooting

1. If the web interface reports that OTP is unavailable, confirm that the OTP terminal is still running and that port `8080` is reachable.
2. Confirm `& $java -version` reports Java 21 or newer before building the OTP graph; a different `java` earlier on `PATH` may select an older runtime.
3. For the commands shown above, run Streamlit from the project root (`OTP_Query_Module`).
4. If Streamlit reports that port `8501` is unavailable, start it with another port such as `8502` and open the matching localhost address.
5. If a fare is unavailable for a transit leg, check that the relevant GTFS fare rule or MTR station pair exists in the local data. Unknown fares are currently counted as zero in the displayed total.
