# Seattle-Bike-Connectivity
Identifying the Minimum Set of New Links Required to Connect a Disjointed Bicycle Network.

## What is here

| Path | What it is |
|---|---|
| `model/connect_network.ipynb` | The model: three methods, Pyomo + Gurobi |
| `model/results/` | Results table, chosen links with street names, maps |
| `verticies.csv` | Trail points (WSDOT GIS data) |
| `trail_connectivity.ipynb` | Original straight-line version (WSDOT GIS trail data) |
| `data/osm/` | Seattle streets and bike lanes from OpenStreetMap, trimmed and compressed |
| `scripts/seattle_bike_osm.py` | Script that downloaded the OSM data |
| `gbfs/`, branch `gbfs-data` | Lime bike data collection (not used in the model yet) |

## The model

Pieces of the network that do not touch are treated as nodes, and candidate links between them
are possible new lanes. The model picks the cheapest links that connect every piece.

**Links follow streets.** Dijkstra first finds the cheapest OSM street route between each pair of
pieces, without passing through a third piece. So following streets is built into the candidate
links and is not a constraint in the optimization. Driveways, parking aisles and private streets
are left out, and one-way rules are ignored.

**Symbols**

| Symbol | Meaning |
|---|---|
| $V$ | pieces; $k$ is the number of pieces; $r$ is the root (largest piece) |
| $E$ | candidate links $e = \lbrace i,j \rbrace$; $A$ is both directions of every link |
| $P_e$ | street edges on the route of link $e$ |
| $L_s$ | length of street edge $s$ in meters |
| $w_s$ | weight of street edge $s$ |
| $a_e$ | meters from the trails to the street at both ends of link $e$ (up to 60 m each) |
| $x_e$ | 1 if link $e$ is built, 0 if not |
| $f_{ij}$ | flow from $i$ to $j$, used only to force connectivity |

### Method A: WSDOT GIS trails only

$V$ = the trail pieces. Every meter of new lane costs 1, and existing OSM lanes get no credit.

```math
\begin{array}{lll}
\displaystyle \min_{x,\,f} & \displaystyle \sum_{e \in E} c_e\, x_e & \\[16pt]
\text{s.t.} & \displaystyle \sum_{(i,v) \in A} f_{iv} - \sum_{(v,j) \in A} f_{vj} = 1 & \forall\, v \in V,\ v \neq r \\[16pt]
 & \displaystyle \sum_{(i,r) \in A} f_{ir} - \sum_{(r,j) \in A} f_{rj} = -(k-1) & \\[16pt]
 & f_{ij} + f_{ji} \leq (k-1)\, x_e & \forall\, e = \{i,j\} \in E \\[8pt]
 & \displaystyle \sum_{e \in E} x_e = k-1 & \\[16pt]
 & x_e \in \{0,1\} & \forall\, e \in E \\[6pt]
 & f_{ij} \geq 0 & \forall\, (i,j) \in A
\end{array}
```

where

```math
c_e = a_e + \sum_{s \in P_e} L_s
```

### Method B: WSDOT GIS trails, OSM trails and protected lanes free

$V$ = the trail pieces, as in A. Street edges that are OSM trails or protected lanes cost 0.

```math
\begin{array}{lll}
\displaystyle \min_{x,\,f} & \displaystyle \sum_{e \in E} c_e\, x_e & \\[16pt]
\text{s.t.} & \displaystyle \sum_{(i,v) \in A} f_{iv} - \sum_{(v,j) \in A} f_{vj} = 1 & \forall\, v \in V,\ v \neq r \\[16pt]
 & \displaystyle \sum_{(i,r) \in A} f_{ir} - \sum_{(r,j) \in A} f_{rj} = -(k-1) & \\[16pt]
 & f_{ij} + f_{ji} \leq (k-1)\, x_e & \forall\, e = \{i,j\} \in E \\[8pt]
 & \displaystyle \sum_{e \in E} x_e = k-1 & \\[16pt]
 & x_e \in \{0,1\} & \forall\, e \in E \\[6pt]
 & f_{ij} \geq 0 & \forall\, (i,j) \in A
\end{array}
```

where

```math
c_e = a_e + \sum_{s \in P_e} w_s L_s, \qquad w_s = \begin{cases} 0 & \text{if } s \text{ is an OSM trail or protected lane} \\ 1 & \text{otherwise} \end{cases}
```

### Method C: OSM trails and protected lanes

$V$ = connected pieces of OSM trails and protected lanes inside the city, at least 500 m long.
Trails are already on the street graph, so there is no $a_e$.

```math
\begin{array}{lll}
\displaystyle \min_{x,\,f} & \displaystyle \sum_{e \in E} c_e\, x_e & \\[16pt]
\text{s.t.} & \displaystyle \sum_{(i,v) \in A} f_{iv} - \sum_{(v,j) \in A} f_{vj} = 1 & \forall\, v \in V,\ v \neq r \\[16pt]
 & \displaystyle \sum_{(i,r) \in A} f_{ir} - \sum_{(r,j) \in A} f_{rj} = -(k-1) & \\[16pt]
 & f_{ij} + f_{ji} \leq (k-1)\, x_e & \forall\, e = \{i,j\} \in E \\[8pt]
 & \displaystyle \sum_{e \in E} x_e = k-1 & \\[16pt]
 & x_e \in \{0,1\} & \forall\, e \in E \\[6pt]
 & f_{ij} \geq 0 & \forall\, (i,j) \in A
\end{array}
```

where

```math
c_e = \sum_{s \in P_e} w_s L_s, \qquad w_s = \begin{cases} 0 & \text{if } s \text{ is an OSM trail or protected lane} \\ 1 & \text{otherwise} \end{cases}
```

In all three, the first two constraints send one unit of flow from the root to every other piece, the
third allows flow only on built links, and the fourth makes the result a tree. This is a minimum
spanning tree over the candidate links, and the notebook checks it against one.

## Results (basic weights: 1 per meter of new lane, 0 on free lanes)

| Method | Pieces | New links | New lanes |
|---|---|---|---|
| A. WSDOT GIS trails only | 29 | 28 | 28.0 km |
| B. WSDOT GIS trails, OSM trails and protected lanes free | 29 | 28 | 12.3 km |
| C. OSM trails and protected lanes | 41 | 40 | 31.6 km |

All solved to optimality. A and B leave out one 80 m trail piece and C leaves out one 973 m piece,
because no street route reaches them. Sharrows, painted lanes and signed bike streets are not counted
as existing. Method B is a comparison: the OSM lanes it uses still need checking (see to-do 5).

Run `model/connect_network.ipynb` from the `model/` folder with Pyomo and a licensed Gurobi.
Set `WEIGHTS = "road_type"` to use the placeholder road-type factors instead.

## To-do

1. Add demand weights based on the GBFS data.
2. Replace the basic 1/0 street weights with better ones. The road-type factors are made up.
3. Make new links follow natural street corridors instead of zigzagging. Basic weights already cut
   sharp turns a lot (method A: 4.5 to 1.5 per km), and a turn penalty in the routing is a next step.
4. Match links to real street names. `chosen_links.csv` lists OSM names; unnamed streets are missing.
5. Investigate why routes on method C seem to overlap existing routes in the current code.
6. Partial credit for upgrading painted lanes, which currently cost the same as a street with no lane.
7. Stretch goal: add elevation (slope) and street condition to the link costs.

## Notes on the data

* **OSM:** `data/osm/` keeps only the columns the model needs. Streets tagged only `cycleway=separate`
  are not counted as protected, because that tag means the lane is mapped as its own line.
  Data © OpenStreetMap contributors, under the
  [Open Database License](https://opendatacommons.org/licenses/odbl/).
* **OSM GPS traces were checked and not used.** Of 4,684 track segments, 4,397 were car
  driver-assist logs and only 63 (197 km) looked like possible bike rides, most of them judged by
  speed alone. That is too few for edge weights. The traces are not in this repo.

## Lime GBFS bike data

Snapshots of where Lime's available (parked) bikes are in Seattle, collected on
GitHub Actions since 2026-11-26. Bikes only, no scooters. Each snapshot has about
2,900 to 3,000 bikes. Use it to estimate where and when trips start and end.

**Where:** the [`gbfs-data`](../../tree/gbfs-data) branch, as
`lime_seattle/YYYY-MM-DD/HHMM.csv.gz`. Each file is one batch of about an hour,
named by its Seattle start time (`2026-11-30/1450.csv.gz` starts at 2:50 PM).

**Format:** gzipped CSV with a header. Each line is **one bike in one snapshot**:

```
ts,bike_id,lat,lon,vehicle_type,is_reserved,is_disabled
1796079009,f67e67cd-9400-4775-ab7d-a7a35b1d064f,47.6162,-122.3076,bike,0,0
1796079009,2909227a-654f-4b44-9446-cf194191c071,47.6186,-122.3254,bike,0,0
```

| Column | Example | Meaning |
|---|---|---|
| `ts` | `1796079009` | Feed timestamp, Unix seconds UTC (this one is 2026-11-30 14:50:09 in Seattle). All bikes in a snapshot share it. |
| `bike_id` | `f67e67cd-9400-...` | Temporary ID, **not** a permanent bike number (see below) |
| `lat`, `lon` | `47.6162`, `-122.3076` | Parked position in degrees, up to 4 decimals (about 10 m); trailing zeros are dropped |
| `vehicle_type` | `bike` | Always `bike` |
| `is_reserved` | `0` | 1 = reserved by a rider (rare) |
| `is_disabled` | `0` | 1 = out of service (always 0 so far) |

**Before using it** (checked on the 93 files up to 2026-11-30 15:40):

* **Drop duplicate rows.** The script asks every 5 minutes, but within a batch the
  feed only changed every 10 minutes, so nearly every snapshot is saved twice. The
  real resolution is about 10 minutes. Use `df.drop_duplicates()`.
* **IDs reset every 15 minutes** (at :00, :15, :30 and :45) for all bikes, so a bike
  cannot be followed through a trip. Compare positions between snapshots instead.
* **Positions jitter.** About 97% of the same-ID moves between snapshots were 30 m or
  less, so treat small moves as the same parked bike.
* **Gaps:** 2026-11-26 14:31 to 18:10, and 2026-11-28 18:54 to 2026-11-29 03:46.
* No routes, and bikes being ridden are not listed. Some changes are Lime staff moving bikes.

Loading code and start/stop instructions are in [gbfs/README.md](gbfs/README.md).
