# Seattle Bike Connectivity

Finding the least new bike lane needed to connect Seattle's disconnected high-quality bike network.

The model is in [`model/model_rev2.ipynb`](model/model_rev2.ipynb). It has a settings cell and then one cell for each of the 7 steps below.

## Objective

Seattle's best bike facilities (trails, other off-street paths and protected bike lanes) come in separate pieces that do not touch. **We want the cheapest set of new bike lanes, along real streets, that joins every one of these pieces into one connected network.**

- Only the **highest-quality facilities** count as pieces to connect. By default these are trails, designated/off-street paths and protected bike lanes, from OSM or SDOT GIS depending on `SOURCE`. The lists are set by `TOP_OSM` and `TOP_GIS`.
- Only pieces **at least 500 m long** are included. Shorter scraps are ignored. The cutoff is adjustable with `MIN_PIECE_M`.
- **Cost** is the length of new lane, weighted by what is already on each street (`WEIGHTS`) and by how steep it is (`ALPHA`). Because of the weights it is not a length, so it is reported in **cost units**: 1 cost unit is the cost of 1 km of brand-new lane on a flat street ($w_e = 1$, $g_e = 0$).
- New lanes may not go on streets steeper than a cap (`MAX_GRADE`), if one is set.

This is a **Steiner tree problem** on the street graph, where each piece counts as one terminal. We solve it with the Mehlhorn method: multi-source Dijkstra, then a minimum spanning tree over candidate links, then expanding the links back into streets. That result is guaranteed to cost at most 2 times the true optimum (see [The math](#the-math)).

## Data sources

| Data | File | Used for |
|---|---|---|
| **OpenStreetMap streets** | `data/osm/seattle_bike_edges.csv.gz`, `data/osm/seattle_bike_nodes.csv.gz` | The street graph that new lanes follow (every run). Each edge has a `bike_facility` tag: `cycleway_path`, `designated_path`, `protected_track`, `painted_lane`, `designated_road`, `sharrow` or `none`. |
| **Seattle boundary** | `data/osm/seattle_boundary.geojson` | Clips the street graph to the city. |
| **SDOT GIS trails and bike lanes** | `verticies_cleaned_combined.csv` | Rows where `source = streets` are multi-use trails, the same points as the older `verticies.csv`. Rows where `source = bike_lanes` are bike facilities, with a `CATEGORY` code. Only in-service lanes are used (`CURRENT_STATUS = INSVC`). |
| **Elevation** | `data/osm/seattle_bike_edges_with_slope.csv.gz` | Elevation of both ends of every OSM edge (`elev1_m`, `elev2_m`), taken from a 30 m elevation grid (`data/seattle_elevation_30m.csv`). |

SDOT GIS `CATEGORY` codes and how the model groups them:

| Code | Meaning | Group |
|---|---|---|
| `BKF-BL` | Bike lane (paint stripe) | painted |
| `BKF-BBL` | Buffered bike lane | painted |
| `BKF-CLMB` | Climbing lane (uphill side only) | painted |
| `BKF-PBL` | Protected bike lane (posts, curb, planters) | protected |
| `BKF-NGW` | Neighborhood greenway (quiet shared street) | greenway |
| `BKF-OFFST` | Off-street path | path |

Notes on the data:

- `data/osm/seattle_bike_nodes_with_elevation.csv.gz` is **broken**: every node has an elevation of 9.4 m. The model takes elevations from the edges-with-slope file instead.
- The OSM export skips some road crossings, which leaves short gaps in trails. One example is the Interurban Trail at N 125th St. `MERGE_M` closes these gaps.
- Divided roads are mapped in OSM as two one-way roadways, but SDOT draws a lane on them as one line. That line can snap onto both roadways and make two parallel copies of the same lane. One example is the Aurora Ave N protected lane at Green Lake, where the copies are 15.1 m apart. `MERGE_M = 20` merges them.
- OSM data © OpenStreetMap contributors, under the [Open Database License](https://opendatacommons.org/licenses/odbl/).
- OSM GPS traces were checked and not used. Of 4,684 track segments, only 63 looked like possible bike rides, which is too few for edge weights. The traces are not in this repo.

## Settings

Everything you are meant to change is in the settings cell, the second cell of the notebook.

| Setting | Default | What it does |
|---|---|---|
| `SOURCE` | `"OSM"` | Which data set the top-quality facilities (the pieces) come from. `"OSM"` uses OSM tags (`TOP_OSM`). `"GIS"` uses SDOT GIS layers snapped to OSM streets (`TOP_GIS`). The streets new lanes follow are always OSM. |
| `WEIGHTS` | see below | Weight $w_e$ for each street treatment: 0 means free, 1 means full cost, 0.5 means half cost. |
| `ALPHA` | `20.0` | Hill penalty $\alpha$. Edge cost is multiplied by $(1 + \alpha g_e)$. 0 ignores hills. With `ALPHA = 10`, a 5% grade costs 1.5 times as much. With 20, it costs 2 times as much. |
| `MAX_GRADE` | `None` | Grade cap $G_{max}$. No new lane on an edge steeper than this, for example `0.08` for 8%. `None` turns the cap off. Free edges ($w_e = 0$) can still be ridden. |
| `MIN_PIECE_M` | `500` | Smallest piece, in meters, that has to be connected. Part of the objective. |
| `MERGE_M` | `20` | Two pieces closer than this, in meters, count as one piece. This fixes missing road crossings and lanes snapped onto both sides of a divided road. |
| `ACCESS_M` | `15` | Dead-end connectors. A top-quality path that just stops (a node with only one edge) gets one straight connector to the closest street node within this many meters. This fixes trails whose link to the street is missing from the data, such as the north end of the Arboretum trail. |
| `SNAP_M` | `15` | GIS only. A street node within this many meters of a SDOT line counts as on that line. |
| `TOP_OSM` | `["cycleway_path", "designated_path", "protected_track"]` | OSM `bike_facility` tags that count as top quality (the pieces) when `SOURCE = "OSM"`. |
| `TOP_GIS` | `["trail", "off-street", "protected"]` | SDOT layers that count as top quality when `SOURCE = "GIS"`. |
| `SKIP_SERVICE`, `SKIP_ACCESS` | driveways, parking aisles, drive-throughs; private, no access | Streets where new lanes are never built. They are removed unless they are a trail. |
| `OSM_EDGES`, `OSM_NODES`, `OSM_SLOPE`, `BOUNDARY`, `SDOT_CSV` | `../data/...` | Input file paths, relative to `model/`. |
| `OUT_FOLDER` | `f"rev2_maps/alpha{ALPHA:g}"` | Where the map images are saved. Each `ALPHA` gets its own folder, for example `rev2_maps/alpha0/` and `rev2_maps/alpha20/`. |

`WEIGHTS` classes and their current values:

| Class | $w$ | OSM tag (`SOURCE = "OSM"`) | SDOT layer (`SOURCE = "GIS"`) |
|---|---|---|---|
| `top` | 0 (always) | anything in `TOP_OSM` | anything in `TOP_GIS` |
| `path` | 0 | `designated_path` (if not in `TOP_OSM`) | off-street (`BKF-OFFST`, if not in `TOP_GIS`). OSM cycleways also land here in a GIS run, since they are not SDOT trails. |
| `protected` | 0 | `protected_track` (if not in `TOP_OSM`) | `BKF-PBL` (if not in `TOP_GIS`) |
| `painted` | 0.5 | `painted_lane` | `BKF-BL`, `BKF-BBL`, `BKF-CLMB` |
| `greenway` | 1 | `designated_road` | `BKF-NGW` |
| `sharrow` | 1 | `sharrow` | (no SDOT layer) |
| `none` | 1 | `none` | everything else |

In a GIS run, an edge is put in a SDOT class when both of its end nodes are within `SNAP_M` of that layer. If an edge is near two layers, the first match in this order wins: trail, off-street, protected, painted, greenway.

Any edge that matches `TOP_OSM` or `TOP_GIS` is put in the `top` class, so it always costs 0, whatever its own weight says. With the default lists, the `path` and `protected` weights only matter if you take those facilities out of the top lists.

## The 7 steps

| Step | What it does | Inputs | Outputs |
|---|---|---|---|
| **1. Load and map** | Reads OSM edges sorted by facility type and the SDOT trails and lanes, then draws them. | data files | maps `1_*` to `4_*` |
| **2. Build the network** | Builds the street graph and every edge vector. | OSM, SDOT, elevation, settings | $N, E, l, w, g, c$, `top`, `steep` |
| **3. Pieces** | Finds the groups of top-quality edges to connect. | `net` | $P$, piece lengths, $r$, $k = \lvert P \rvert$; map `5_pieces` |
| **4. Multi-source Dijkstra** | Starts at every node of every piece at once (distance 0) and spreads out along $c_e$. Each street node gets its nearest piece and distance. Steep edges are skipped. | `net`, $P$ | $d(n)$, `near[n]`, `pred[n]`; map `6_regions` |
| **5. Candidate links** | For every street edge $(u, v)$ whose ends belong to different pieces (the red borders on the regions map), the cost is $d(u) + c_{uv} + d(v)$. Keeps the cheapest one per pair of pieces. | $d$, `near`, `pred` | $L$ = `links[(a,b)] = (cost, u, v)`; map `8_links` |
| **6. Minimum spanning tree** | Pyomo flow model solved with Gurobi. Picks $k-1$ links that connect all pieces at the least cost. | $L$, $k$, $r$ | chosen links; map `9_mst` |
| **7. Expand** | Turns each chosen link back into its street edges with `pred`, and sets $x_e = 1$. A street shared by two links is counted once. Lists street names per link. | chosen links, `pred` | $x_e$, table of streets, network cost and new-lane km; maps `10_final`, `11_facilities_new` |

## The network (Step 2)

`build_network` builds these variables. All edge vectors are in the same order as $E$.

| Variable | Meaning |
|---|---|
| $N$ (`N`) | Street nodes (intersections and corners) inside Seattle that touch at least one kept edge. |
| `x`, `y` | Longitude and latitude of each node. |
| $E$ (`E`) | Street edges $e = (i, j)$ with $i < j$. One-way rules are ignored, so each street is listed once, and the shortest copy is kept. |
| `i`, `j` | The two end nodes of each edge. |
| $l_e$ (`l`) | Length of the edge in meters. |
| `treatment` | `WEIGHTS` class of the edge (`top`, `path`, `protected`, ...). |
| `top` | True if the edge is part of a top-quality path. The pieces are built from this. |
| $w_e$ (`w`) | Weight from `WEIGHTS[treatment]`. |
| $z_i$ | Elevation of node $i$ in meters. |
| $g_e$ (`g`) | Grade: $g_e = \lvert z_i - z_j \rvert / l_e$. This uses only the two end points, so it is approximate on long edges. Grades from a 30 m grid are noisy on short edges and bridges. |
| $c_e$ (`c`) | Cost: $c_e = w_e\, l_e\, (1 + \alpha\, g_e)$. |
| `steep` | True if $g_e > G_{max}$ and $w_e > 0$, meaning new lane is not allowed here. |
| `name`, `facility`, `wkt` | OSM street name, OSM bike tag and the line geometry used for drawing. |

**Dead-end connectors (`ACCESS_M`).** Some trails stop a few meters short of a street because the link between them is missing from the OSM data. At the end of `build_network`, every top-quality node with only one edge in the whole graph (a dead end) gets one straight connector edge to the closest street node within `ACCESS_M` (15 m) that it isn't already joined to. A connector is named `(connector)` and costs its length like a new lane ($w_e$ = `WEIGHTS["none"]`, $g_e = 0$). Only dead ends get connectors, so a trail running beside a street behind a fence, or under a bridge, is not joined to that street. The notebook prints each connector with its length and location so you can check it. With the current settings, OSM gets 130 connectors and GIS gets 85.

## How pieces are defined (Step 3)

1. Take only the **top-quality edges** (`top` is True): edges whose OSM tag is in `TOP_OSM`, or that snap to a SDOT layer in `TOP_GIS`. This is not the same as "$w_e = 0$". Setting protected lanes to 0 makes them free to ride, but does not turn them into pieces that must be connected.
2. Join top-quality nodes from different groups that are within `MERGE_M` (20 m) of each other, using a gap edge of length 0. This closes missing road crossings and merges the two copies of a lane on a divided road.
3. Each **connected group** of these edges is a candidate piece.
4. Keep groups at least `MIN_PIECE_M` long. Drop any group that sits only on a street island no street joins to the rest of Seattle, since it can never be reached.
5. Sort the pieces biggest first. The **root** $r$ is piece 0, the biggest.

There is **no single terminal node per piece**. Every edge inside a piece costs 0, so reaching any node of a piece reaches all of it. The whole piece acts as the terminal ($T = P$).

## Multi-source Dijkstra (Step 4)

`multi_source_dijkstra` labels every street node with its nearest piece and how much it costs to get there.

| Variable | Meaning |
|---|---|
| `adj` | Neighbor list of the street graph: `adj[i]` = list of (neighbor $j$, cost $c_e$). Each edge is added in both directions. Steep edges are left out. |
| $d(n)$ (`d[n]`) | Cheapest cost, the sum of $c_e$, from node $n$ to **any** piece. |
| `near[n]` | The piece that cost belongs to, so node $n$ is in that piece's region. |
| `pred[n]` | The node before $n$ on that cheapest path. It is `None` for nodes inside a piece. Following `pred` back from any node gives its path to the piece. |

How it works:

1. Every node of every piece starts at $d = 0$, labeled with its own piece, and is put in a heap (priority queue).
2. Repeatedly take the node with the smallest $d$ that is not finished yet, and try each neighbor $m$:

```math
\text{if } d(n) + c_{nm} < d(m): \quad d(m) \leftarrow d(n) + c_{nm}, \quad \text{near}(m) \leftarrow \text{near}(n), \quad \text{pred}(m) \leftarrow n
```

3. Stop when the heap is empty. Nodes on street islands that no piece can reach get no label.

The searches from all pieces grow outward together, and the first one to reach a node claims it. The nodes each piece claims form its **region**, which is a Voronoi region on the street map (map `6_regions`). New links between two pieces start where their regions touch.

## Candidate links (Step 5)

`candidate_links` finds, for each pair of neighboring pieces, the cheapest way found to join them.

| Variable | Meaning |
|---|---|
| Border edge | A street edge $(u, v)$ with $\text{near}(u) \neq \text{near}(v)$. These are the red streets on the regions map. |
| $L$ (`links`) | Candidate links: `links[(a, b)] = (cost, u, v)` with $a < b$. Here $(u, v)$ is the border edge used, and $u$ is on piece $a$'s side. |
| $c_{ab}$ | Cost of the link (below). |
| $P_{ab}$ | Street path of the link, rebuilt by `link_path(u, v, pred)`. It walks `pred` back from $u$ to piece $a$, flips that, then walks `pred` back from $v$ to piece $b$. |

Going from piece $a$ to $u$, across the border edge, then from $v$ to piece $b$ costs:

```math
c_{ab} = d(u) + c_{uv} + d(v) = \sum_{e \in P_{ab}} c_e
```

Many border edges join the same two pieces, so only the cheapest is kept:

```math
c_{ab} = \min_{(u,v):\ \text{near}(u) = a,\ \text{near}(v) = b} \big[\, d(u) + c_{uv} + d(v) \,\big]
```

Steep border edges are skipped. The candidate links are drawn on map `8_links`, colored by cost.

## Minimum spanning tree (Step 6)

`solve_mst` builds a Pyomo model in the course style and solves it with Gurobi. The full formulation is in [The math](#the-math).

| Variable | Meaning |
|---|---|
| `m.P` | Pieces $0, \dots, k-1$. |
| `m.L`, `m.A` | Candidate links $L$, and both directions $A$ of every link. |
| `m.x[a, b]` | $x_{ab} \in \{0,1\}$: 1 if link $(a, b)$ is built. |
| `m.f[a, b]` | $f_{ab} \ge 0$: flow from piece $a$ to piece $b$. |
| `m.obj` | $\min \sum c_{ab} x_{ab}$. |
| `m.flow` | Flow balance: $-(k-1)$ at the root, $+1$ at every other piece. |
| `m.link` | $f_{ab} + f_{ba} \le (k-1)\, x_{ab}$. |
| `m.tree` | $\sum x_{ab} = k-1$. |
| `m.grade` | $x_{ab} = 0$ for links whose path has a steep edge (`steep_links`). This list is empty by construction, so it is only a check. |

Before solving, the cell checks that every piece can still reach the root through candidate links. If a grade cap cuts a piece off, it stops and says which pieces. After solving, it prints the solver status, the number of links built (which should be $k-1$) and the tree cost. The chosen links are drawn in red on map `9_mst`, with the unused candidates faint.

## Expand (Step 7)

`expand` turns the chosen links back into real streets.

| Variable | Meaning |
|---|---|
| $x_e$ (`x_e`) | 1 if street edge $e$ is on the path of any chosen link, 0 if not. It is stored per edge, so a street shared by two links is counted once. |
| `link_table` | One row per chosen link: the pieces it joins, its cost in cost units, its meters of new lane and the street names it follows in order. |

The cell reports three numbers:

```math
\text{tree cost} = \sum_{(a,b) \in L} c_{ab}\, x_{ab}
\qquad
\text{network cost} = \sum_{e \in E} c_e\, x_e
\qquad
\text{new lane} = \sum_{e \in E:\ w_e > 0} l_e\, x_e
```

- The **tree cost** is the Step 6 objective, the sum of the chosen link costs. If two links run along the same street, that street is counted twice. In cost units.
- The **network cost** adds up $c_e$ over the built streets, counting each street once. So it can only be equal to or lower than the tree cost. This is the real cost of the final network. In cost units.
- **New bike lane** is the real length, in km, of the built streets that are not already free ($w_e > 0$). It includes painted lanes that would be upgraded. It differs from the network cost because of fractional weights (for example painted = 0.5) and the hill factor.

Two maps are drawn:

- `10_final`: the pieces in black and the new lanes in red.
- `11_facilities_new`: the Step 1 facility map for the current `SOURCE`, with the new lanes in red on top.

## The math

### Notation

| Symbol | Meaning |
|---|---|
| $P$ | Pieces, indexed $p = 0, \dots, k-1$. $r$ is the root (the biggest piece). |
| $L$ | Candidate links $(a, b)$ between pieces $a < b$, from Step 5. |
| $A$ | Both directions of every link: $(a,b)$ and $(b,a)$. |
| $P_{ab}$ | Street edges on the path of link $(a,b)$. |
| $c_{ab}$ | Cost of link $(a,b)$: $d(u) + c_{uv} + d(v) = \sum_{e \in P_{ab}} c_e$. |
| $x_{ab}$ | 1 if link $(a,b)$ is built, 0 if not. |
| $f_{ab}$ | Flow from piece $a$ to piece $b$. It is only used to force the tree to be connected. |

### Edge cost

In words: each street edge costs its length, times its treatment weight, times a hill factor.

```math
c_e = w_e \, l_e \, (1 + \alpha \, g_e), \qquad g_e = \frac{\lvert z_i - z_j \rvert}{l_e}
```

### Objective

In words: build the least total weighted length of new bike lane.

```math
\min_{x,\,f} \; \sum_{(a,b) \in L} c_{ab} \, x_{ab}
```

### Constraints

**Flow balance.** The root sends one unit of flow to every other piece, so it sends out $k-1$ in total. Every other piece keeps exactly 1. Flow can only reach a piece along built links, so every piece must be connected to the root.

```math
\sum_{(i,p) \in A} f_{ip} - \sum_{(p,j) \in A} f_{pj} = 1 \quad \forall\, p \in P,\ p \neq r
\qquad\qquad
\sum_{(i,r) \in A} f_{ir} - \sum_{(r,j) \in A} f_{rj} = -(k-1)
```

**Flow only on built links.** Flow may use a link in either direction only if the link is built, and at most $k-1$ units can use it.

```math
f_{ab} + f_{ba} \le (k-1)\, x_{ab} \quad \forall\, (a,b) \in L
```

**Tree size.** A tree that connects $k$ pieces has exactly $k-1$ links.

```math
\sum_{(a,b) \in L} x_{ab} = k-1
```

**Grade cap.** No new lane on a street steeper than $G_{max}$, unless the street is already free. The tree chooses links, not single streets, so this is enforced on the street graph: steep edges are removed before Dijkstra, so no candidate link can use one. The Pyomo model also fixes these links to 0 as a check. If the cap leaves a piece with no allowed link, the notebook stops and lists the cut-off pieces.

```math
x_{ab} = 0 \quad \forall\, (a,b) \in L \text{ with some } e \in P_{ab}:\ g_e > G_{max},\ w_e > 0
```

**Domains.** Links are built or not built, and flow cannot be negative.

```math
x_{ab} \in \{0, 1\} \quad \forall\, (a,b) \in L
\qquad\qquad
f_{ab} \ge 0 \quad \forall\, (a,b) \in A
```

### Why this works (Mehlhorn approximation)

The exact problem, finding the cheapest set of streets that joins all pieces, is a **Steiner tree problem**. That problem is NP-hard. We use the classic approximation instead:

1. **Distance network.** Kou, Markowsky and Berman (1981) build a complete graph between terminals, using shortest-path distances, and take its minimum spanning tree. Mehlhorn (1988) showed the same guarantee holds when you only use the links between neighboring Voronoi regions. Those regions come from one multi-source Dijkstra (Step 4), and the links are the border edges (Step 5). This is much faster.
2. **MST.** The flow model in Step 6 is an exact minimum spanning tree over those candidate links.
3. **Expand.** Each chosen link becomes its street path (Step 7). Shared streets are counted once, so the final cost can only go down.

**Guarantee:** the result costs at most $2(1 - 1/\ell)$ times the optimal Steiner tree, where $\ell$ is the number of leaves in the optimal tree. In practice it is usually much closer than that.

References:

- L. Kou, G. Markowsky, L. Berman (1981). A fast algorithm for Steiner trees. *Acta Informatica* 15, 141–145.
- K. Mehlhorn (1988). A faster approximation algorithm for the Steiner problem in graphs. *Information Processing Letters* 27(3), 125–128.

## Current results

These use the default top-quality lists (trails, designated/off-street paths and protected lanes), the current `WEIGHTS` (painted 0.5, everything else not top 1), no grade cap, `MIN_PIECE_M = 500`, `MERGE_M = 20` and `ACCESS_M = 15`. Maps for each run are in `model/rev2_maps/alpha0/` and `model/rev2_maps/alpha20/`.

| `SOURCE` | `ALPHA` | Pieces $k$ | Links built | Tree cost $\sum c_{ab} x_{ab}$ (cost units) | Network cost $\sum c_e x_e$ (cost units) | New bike lane, $w_e > 0$ (km) |
|---|---|---|---|---|---|---|
| OSM | 0 | 37 | 36 | 21.9 | 21.7 | 26.6 |
| GIS | 0 | 34 | 33 | 19.9 | 19.7 | 24.0 |
| OSM | 20 | 37 | 36 | 39.8 | 39.6 | 30.9 |
| GIS | 20 | 34 | 33 | 37.5 | 37.3 | 27.5 |

With `ALPHA = 20`, the hill penalty roughly doubles the cost, but the new lane gets only 3.5 to 4.3 km longer. The dead-end connectors lowered the OSM tree cost at `ALPHA = 0` from 23.7 to 21.9, mostly by giving trails such as the Arboretum trail a short way out at their far end.

All runs solve to optimality. Adding paths and protected lanes to the top lists raises the cost, compared with trails only. Those facilities were already free to ride, but now every stretch of them 500 m or longer is a piece that must be connected.

The last column counts every built edge that is not free. That includes painted lanes that would be upgraded, not only brand-new lanes.

## Running it

Open `model/model_rev2.ipynb` from the `model/` folder and run all cells. It needs pandas, numpy, matplotlib, scipy, networkx, Pyomo and a licensed Gurobi. Change settings only in the settings cell, then rerun everything below it. One full run takes about a minute.

The earlier model, `model/connect_network.ipynb` (methods A, B and C, with results in `model/results/`), is kept for comparison.

## Open items

1. **GIS snapping** (`SNAP_M`). With 15 m, some SDOT trails, mainly the Duwamish, split into several pieces. Test a larger value without catching parallel streets. GIS snapping also marks about 122 km of street as protected, while SDOT lists 79 km. Short cross streets at intersections probably pick up the class. This matters more now that protected lanes are top quality, because wrongly snapped edges can become pieces. Snapping a divided-road lane to one side only would be the proper fix for the Aurora case.
2. **Grade data is noisy.** The 30 m grid makes short edges and bridges look very steep. Caps of 8–12% make both runs infeasible. Smoothing the grade over at least 30 m would help.
3. **Zigzag routes** in North Seattle. A turn penalty in Dijkstra is a possible fix.
4. **Piece size.** 500 m may be too long. Revisit `MIN_PIECE_M`.
5. **Demand weights** from the Lime GBFS data (below).
6. **Street condition** as another cost term.

## What else is here

| Path | What it is |
|---|---|
| `model/model_rev2.ipynb` | The current model (this README) |
| `model/rev2_maps/alpha0/`, `model/rev2_maps/alpha20/` | Maps saved by the notebook, one folder per `ALPHA` |
| `model/connect_network.ipynb`, `model/results/` | Earlier model and its results |
| `trail_connectivity.ipynb` | Original straight-line version |
| `scripts/seattle_bike_osm.py` | Downloads the OSM data |
| `scripts/Seattle_elevation_to_CSV.ipynb` | Builds the elevation grid and edge slopes |
| `gbfs/`, branch `gbfs-data` | Lime bike data collection |

## Lime GBFS bike data

These are snapshots of where Lime's available (parked) bikes are in Seattle, collected on GitHub Actions since 2026-11-26. They cover bikes only, no scooters. Each snapshot has about 2,900 to 3,000 bikes. Use them to estimate where and when trips start and end. The model does not use them yet.

**Where:** the [`gbfs-data`](../../tree/gbfs-data) branch, as `lime_seattle/YYYY-MM-DD/HHMM.csv.gz`. Each file is one batch of about an hour, named by its Seattle start time.

**Format:** gzipped CSV, one row per bike per snapshot. The columns are `ts`, `bike_id`, `lat`, `lon`, `vehicle_type`, `is_reserved` and `is_disabled`.

**Before using it:**

- **Drop duplicate rows.** The real resolution is about 10 minutes.
- **IDs reset every 15 minutes**, so you can't follow a bike through a trip. Compare positions between snapshots instead.
- **Positions jitter** by up to about 30 m.
- **There are gaps:** 2026-11-26 14:31 to 18:10, and 2026-11-28 18:54 to 2026-11-29 03:46.

Loading code and start/stop instructions are in [gbfs/README.md](gbfs/README.md).
