# 🚦 IRIS — Intelligent Real-time Infrastructure for Smart Traffic Management

An edge–cloud traffic management system for Kathmandu. Camera feeds are processed
**locally** by YOLO edge nodes, which publish compact density telemetry to a cloud
core. The core dynamically re-weights a real OpenStreetMap road graph so an A\*
search routes drivers around live congestion, and a React dashboard visualises
everything in real time.

![IRIS demo](docs/demo.gif)

---

## Architecture

```
┌─────────────────────── EDGE LAYER ───────────────────────┐
│  CCTV / video / RTSP                                     │
│        ↓                                                 │
│  YOLO (Ultralytics) + OpenCV lane-polygon masking        │
│        ↓  per-lane density → per-approach aggregate      │
│  iris_edge.py  ── compact JSON telemetry (~1 Hz) ──┐     │
│                                                    │     │
│  sumo_simulator.py (synthetic ground truth) ───────┤     │
└────────────────────────────────────────────────────┼─────┘
                                                     ↓
┌─────────────────────── CLOUD CORE ───────────────────────┐
│  FastAPI  ──►  MongoDB (Motor, async)                    │
│      └──────►  OSMnx / NetworkX graph weight updates     │
│                        ↓                                 │
│                   A\* route search                        │
└──────────────────────────┬───────────────────────────────┘
                           ↓
                  React + Leaflet dashboard
```

**Design principle:** video never leaves the edge. Only a few hundred bytes of
JSON per intersection per second cross the network, which keeps bandwidth and
latency low enough to scale to many junctions.

**Source-agnostic ingestion:** the camera pipeline and the SUMO simulator emit
the *identical* payload schema, so the backend, routing engine and dashboard
cannot tell them apart. This allows city-scale validation without physical cameras.

---

## Features

- **Edge computer vision** — YOLO vehicle detection with per-lane polygon ROIs;
  density derived from pixel occupancy inside each lane, not just box counts.
- **Flexible topology** — any number of approaches per intersection and any
  number of lanes per approach, defined by an interactive calibration tool.
- **Dynamic routing** — A\* over a real Kathmandu OSM graph (**8,579 nodes /
  21,771 edges**) whose edge weights update from live telemetry.
- **Async cloud core** — FastAPI + MongoDB with non-blocking graph updates and
  cached intersection→node resolution.
- **Live dashboard** — React + Leaflet with congestion-coded markers, a click-to-route
  planner, and a traffic reset control.
- **Simulation harness** — SUMO/TraCI generates ground-truth lane occupancy for
  stress-testing the routing logic.

---

## Tech stack

| Layer | Technologies |
|---|---|
| Edge / CV | Python, Ultralytics YOLO, OpenCV, NumPy |
| API | FastAPI, Uvicorn, Pydantic |
| Database | MongoDB, Motor (async driver) |
| Routing | OSMnx, NetworkX, A\* with haversine heuristic |
| Frontend | React, Vite, Leaflet / React-Leaflet, Axios |
| Simulation | Eclipse SUMO, TraCI |
| Streaming | VLC / RTSP (optional) |

---

## Repository structure

```
IRIS/
├── backend_server.py           # FastAPI cloud core
├── routing_utils.py            # graph loading, nearest-node lookup, A*
├── setup_road_network.py       # one-time OSM graph download + serialization
├── setup_intersection.py       # interactive lane/approach calibration tool
├── iris_edge.py                # YOLO edge node
├── edge_config.yaml            # per-intersection edge configuration
├── ktm_kalimati_01_map.json    # generated ROI map (committed)
├── sumo_simulator.py           # SUMO → same telemetry schema
├── generate_sumo_network.py    # builds N-way SUMO network programmatically
├── generate_routes.py          # builds matching SUMO demand
├── cross.nod.xml / cross.edg.xml   # SUMO intersection blueprint
├── simple.net.xml / simple.rou.xml # compiled SUMO network + demand
├── test_routing.py             # routing sanity checks
└── iris-dashboard/             # React + Vite frontend
```

---

## Prerequisites

- **Python 3.11+** (developed on 3.15)
- **Node.js 18+** and npm
- **MongoDB** running locally on `27017`
- **Eclipse SUMO** *(optional, for simulation)*

> ⚠️ **SUMO must be a native install.** The Flatpak build is sandboxed and TraCI
> cannot reach its socket. Use `pip install eclipse-sumo` or the official binary
> tarball, and make sure `sumo`, `sumo-gui` and `netconvert` are on your `PATH`.

---

## Installation

```bash
git clone git@github.com:DOOMBOT0/IRIS.git
cd IRIS

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd iris-dashboard && npm install && cd ..
```

Start MongoDB (Fedora):

```bash
sudo systemctl start mongod
```

### Assets not stored in this repo

| Asset | How to obtain |
|---|---|
| Traffic video (`*.mp4`) | Place your own footage in the project root and set `video_source` in `edge_config.yaml`. Any road-traffic clip works. |
| YOLO weights (`*.pt`) | Downloaded automatically by Ultralytics on first run. |
| Road graph (`*.pkl`) | Generated locally — see Setup below. |
| OSMnx `cache/` | Regenerated automatically. |

---

## Setup

### 1. Build the road network (once)

```bash
python setup_road_network.py
```

Downloads the Kathmandu road network from OpenStreetMap and serializes it to
`kathmandu_road_network.pkl`. Takes a minute or two; subsequent loads are instant.

### 2. Calibrate an intersection

```bash
python setup_intersection.py
```

Click points on the video frame to outline a lane, then:

| Key | Action |
|---|---|
| `l` | Finish the current **lane** |
| `a` | Finish the current **approach** (a group of lanes) |
| `c` | Clear the current points |
| `s` | Save and exit |

Writes `<intersection_id>_map.json`. Repeat per intersection — draw as many
approaches and lanes as the junction actually has (3-way, 4-way, 5-way…).

---

## Running

Open four terminals:

| # | Command | Purpose |
|---|---|---|
| 1 | `python backend_server.py` | API on `:8000` |
| 2 | `cd iris-dashboard && npm run dev` | Dashboard on `:5173` |
| 3 | `python iris_edge.py` | Camera edge node |
| 4 | `python sumo_simulator.py` | *(optional)* synthetic node |

Then open **http://localhost:5173**.

**Using the dashboard:** click the map once to set a start point and again to set
a destination, then **Calculate Route**. The polyline follows the current
congestion-weighted graph. **Reset Traffic** restores baseline edge weights.

---

## API

Interactive documentation is served at **http://127.0.0.1:8000/docs**.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/telemetry/density` | Ingest edge telemetry |
| `GET` | `/api/v1/intersections` | All intersections with live density |
| `POST` | `/api/v1/route` | Congestion-aware A\* route |

### Telemetry schema

```json
{
  "intersection_id": "KTM_KALIMATI_01",
  "latitude": 27.698401,
  "longitude": 85.299397,
  "density_score": 48.5,
  "vehicle_count": 7,
  "approaches": [
    {
      "approach_id": "approach_1",
      "total_density": 48.5,
      "total_count": 7,
      "lanes": [
        { "lane_id": "lane_1", "density": 52.1, "count": 4 },
        { "lane_id": "lane_2", "density": 44.9, "count": 3 }
      ]
    }
  ],
  "timestamp": "2026-12-26T12:00:00+00:00"
}
```

`density_score` and `vehicle_count` are intersection-level aggregates consumed by
the dashboard; `approaches` carries the full per-lane breakdown.

---

## Configuration

`edge_config.yaml`:

```yaml
intersection_id: "KTM_KALIMATI_01"
latitude: 27.698401
longitude: 85.299397
video_source: "traffic.mp4"     # local file, webcam index, or rtsp:// URL
send_interval_frames: 30        # telemetry cadence
scale_factor: 0.5               # preview window scale
```

**Adding an intersection:** create a new config with a unique `intersection_id`
and real GPS coordinates, calibrate it with `setup_intersection.py`, and launch a
second edge process. No backend or frontend changes are required — the backend
upserts by `intersection_id` and the dashboard renders whatever it receives.

> Restart the backend after changing an intersection's coordinates: the
> nearest-node lookup is cached per `intersection_id`.

---

## Performance notes

Telemetry ingestion initially timed out under concurrent load from two sources.
Three changes eliminated it:

1. **Cached node resolution.** Finding the nearest OSM node was an O(8,579)
   `geopy.geodesic` scan *per request*. It now runs once per intersection.
2. **Blocking work off the event loop.** The A\* route handler was `async def`,
   so its CPU-bound search blocked the entire event loop. Declaring it `def`
   dispatches it to Starlette's threadpool instead.
3. **Bounded request rate.** The simulator reports every 10 steps rather than
   every step, and the edge node skips a send if the previous one is still in
   flight, so requests cannot pile up.

Graph weight updates run as FastAPI background tasks, so the HTTP response never
waits on graph mutation.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `461 Unsupported transport` on RTSP | Set `OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp` **before** `import cv2`, and check the VLC `--sout` chain uses `sdp=` (not `dp=`). For demos, a local file is more reliable. |
| `Could not connect to TraCI server` | SUMO exited before TraCI attached — usually a Flatpak install, or a route referencing an edge name that doesn't exist in the network. Run `sumo-gui -n simple.net.xml -r simple.rou.xml` directly to see the real error. |
| `The edge 'X' ... is not known` | Edge IDs in `simple.rou.xml` must match `simple.net.xml` **exactly** — watch for stray whitespace inside XML attribute quotes. |
| `500` on `GET /intersections` | A stored document is missing a field required by the response model. Clear stale records: `db.intersection_telemetry.deleteMany({})`. |
| Edge node hangs at startup | Usually `cv2.VideoCapture` blocking on an unreachable RTSP URL. Point `video_source` at a local file to isolate. |
| `qt.qpa.plugin: ... "wayland"` | Harmless. Silence with `export QT_QPA_PLATFORM=xcb`. |
| Fontconfig warnings from SUMO GUI | Harmless Fedora font-config noise. |

---

## Known limitations

- **Intersection-level routing granularity.** Per-lane densities are measured and
  displayed, but graph weights are updated using the intersection's aggregate
  congestion. Mapping an individual camera polygon to a specific *directed* OSM
  edge requires camera calibration (a homography matrix from known real-world
  control points), which is out of scope for this prototype.
- **Density is a pixel-coverage proxy.** It measures the share of a lane polygon's
  area covered by vehicle bounding boxes, so it is sensitive to how tightly the
  polygon hugs the lane. It is not vehicles-per-kilometre.
- **Single-host deployment.** All components run on one machine; there is no
  authentication or TLS. A production deployment would need both.
- **Model choice.** YOLOv8/YOLO11 Nano were chosen for stability and edge inference
  speed. The pipeline is model-agnostic — swapping the `.pt` filename is sufficient.

---

## Roadmap

- [ ] Camera calibration (homography) for lane → directed-edge mapping
- [ ] Adaptive signal timing via SUMO TraCI closed-loop control
- [ ] Emergency vehicle preemption
- [ ] Multi-camera fusion per intersection
- [ ] Historical analytics and congestion prediction

---

## License

Add your license here (MIT is a reasonable default for academic projects).

## Authors

Final-year project — Kathmandu Engineering College.