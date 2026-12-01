"""
Download the Seattle bike network from OpenStreetMap in tiles, merge the
tiles into one graph, and export nodes + edges.

Why tiles: the OSM website export (and some tools) refuse areas over 50,000
nodes. This script splits Seattle's bounding box into an N x N grid, pulls
each tile from the Overpass API with OSMnx, saves each tile to disk (so a
crash or rate limit doesn't lose progress), then merges them. OSM node ids
are global, so a node that appears in two tiles is the same node and merges
automatically. Simplification is done once, AFTER merging, so edges that
cross tile borders are stitched back together correctly.

Outputs (in ./output by default):
  seattle_bike_nodes.csv      one row per node (osmid, x=lon, y=lat, ...)
  seattle_bike_edges.csv      one row per edge (u, v, key, length_m, tags, bike_facility, ...)
  seattle_bike.gpkg           same data as GIS layers "nodes" and "edges" (QGIS/ArcGIS)
  seattle_bike.graphml        full graph, reload with osmnx.load_graphml()
  seattle_bike_facilities_*   same files but ONLY edges that are bike infrastructure

Run:
  pip install osmnx            (or: conda install -c conda-forge osmnx)
  python seattle_bike_osm.py                 # 4x4 tiles (default)
  python seattle_bike_osm.py --tiles 6       # smaller tiles if Overpass times out
  python seattle_bike_osm.py --dem seattle_dem.tif   # also add elevation + slope
"""

import argparse
import time
from pathlib import Path

import networkx as nx
import osmnx as ox

# Seattle city limits bounding box (lon/lat): west, south, east, north
SEATTLE_BBOX = (-122.46, 47.48, -122.22, 47.74)

# Extra OSM way tags to keep (beyond OSMnx defaults) so bike lanes can be
# told apart from plain roads, and for cost / road-damage modelling later.
BIKE_TAGS = [
    "cycleway", "cycleway:left", "cycleway:right", "cycleway:both",
    "bicycle", "segregated", "surface", "smoothness", "incline",
    "foot", "sidewalk", "parking:lane:both", "lit",
]

# What counts as existing bike infrastructure
FACILITY_CYCLEWAY_VALUES = {
    "lane", "track", "opposite_lane", "opposite_track",
    "separate", "buffered_lane", "share_busway", "shared_lane",
}


def _vals(x):
    """OSM tag values can be a string, a list, or ';'-separated."""
    if x is None:
        return set()
    if isinstance(x, (list, tuple, set)):
        out = set()
        for v in x:
            out |= _vals(v)
        return out
    return {s.strip() for s in str(x).split(";")}


def classify_bike_facility(d):
    """Return a short label for the bike facility on an edge, or 'none'."""
    if "cycleway" in _vals(d.get("highway")):
        return "cycleway_path"              # off-street path / trail
    if "designated" in _vals(d.get("bicycle")) and _vals(d.get("highway")) & {
        "path", "footway", "track", "pedestrian"
    }:
        return "designated_path"
    lane_vals = set()
    for k in ("cycleway", "cycleway:left", "cycleway:right", "cycleway:both"):
        lane_vals |= _vals(d.get(k))
    # "separate" is not used: it only says the bike lane is mapped as its own line
    if lane_vals & {"track", "opposite_track"}:
        return "protected_track"
    if lane_vals & {"lane", "opposite_lane", "buffered_lane"}:
        return "painted_lane"
    if lane_vals & {"shared_lane", "share_busway"}:
        return "sharrow"
    if "designated" in _vals(d.get("bicycle")):
        return "designated_road"
    return "none"


def make_tiles(bbox, n):
    w, s, e, nn = bbox
    dx, dy = (e - w) / n, (nn - s) / n
    for i in range(n):
        for j in range(n):
            yield (i, j), (w + i * dx, s + j * dy, w + (i + 1) * dx, s + (j + 1) * dy)


def download_tile(tile_bbox):
    # simplify=False: keep every node so tiles stitch cleanly at borders.
    # retain_all=True: keep small disconnected pieces (that's the point of
    #                  the project, we want the disconnected parts!).
    # truncate_by_edge=True: keep ways that cross the tile border.
    return ox.graph_from_bbox(
        tile_bbox,
        network_type="bike",
        simplify=False,
        retain_all=True,
        truncate_by_edge=True,
    )


def download_all_tiles(bbox, n, tile_dir, pause=2.0):
    tile_dir.mkdir(parents=True, exist_ok=True)
    graphs = []
    for (i, j), tb in make_tiles(bbox, n):
        f = tile_dir / f"tile_{i}_{j}.graphml"
        if f.exists():
            print(f"tile {i},{j}: already downloaded, loading {f.name}")
            graphs.append(ox.load_graphml(f))
            continue
        for attempt in range(1, 4):
            try:
                print(f"tile {i},{j}: downloading {tb} (attempt {attempt})")
                G = download_tile(tb)
                break
            except ValueError as ex:
                # OSMnx raises this when a tile has no bikeable ways (e.g. open water)
                print(f"tile {i},{j}: empty ({ex}); skipping")
                G = None
                break
            except Exception as ex:  # network / Overpass errors
                print(f"tile {i},{j}: failed ({ex}); retrying in {30 * attempt}s")
                time.sleep(30 * attempt)
        else:
            raise RuntimeError(f"tile {i},{j} failed 3 times; rerun the script to resume")
        if G is None:
            continue
        ox.save_graphml(G, f)
        print(f"tile {i},{j}: {len(G):,} nodes, {G.number_of_edges():,} edges")
        graphs.append(G)
        time.sleep(pause)  # be polite to the public Overpass server
    return graphs


def merge_tiles(graphs):
    G = nx.compose_all(graphs)  # same OSM node id -> same node, edges dedupe on (u, v, key)
    G.graph["crs"] = "epsg:4326"
    G.graph.pop("simplified", None)
    return G


def finish_graph(G, dem=None):
    # Flag bike infrastructure BEFORE simplifying, then tell simplify not to
    # merge a lane segment with a no-lane segment.
    for u, v, k, d in G.edges(keys=True, data=True):
        d["bike_facility"] = classify_bike_facility(d)
        d["is_bike_facility"] = d["bike_facility"] != "none"
    G = ox.simplify_graph(G, edge_attrs_differ=["bike_facility"])
    G = ox.distance.add_edge_lengths(G)  # 'length' in meters
    if dem:
        G = ox.elevation.add_node_elevations_raster(G, dem, cpus=1)
        G = ox.elevation.add_edge_grades(G, add_absolute=True)  # 'grade', 'grade_abs' (rise/run)
    return G


def _flatten(df):
    # lists (from simplified edges) -> "a;b;c" so CSV/GPKG are clean
    for c in df.columns:
        if df[c].dtype == object and c != "geometry":
            df[c] = df[c].apply(lambda x: ";".join(map(str, x)) if isinstance(x, list) else x)
    return df


def export(G, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    nodes, edges = ox.graph_to_gdfs(G)
    nodes, edges = _flatten(nodes), _flatten(edges)
    nodes.drop(columns="geometry").to_csv(out_dir / f"{name}_nodes.csv")
    e = edges.copy()
    e["geometry_wkt"] = e.geometry.to_wkt()
    e.drop(columns="geometry").to_csv(out_dir / f"{name}_edges.csv")
    gpkg = out_dir / f"{name}.gpkg"
    nodes.to_file(gpkg, layer="nodes", driver="GPKG")
    edges.to_file(gpkg, layer="edges", driver="GPKG")
    ox.save_graphml(G, out_dir / f"{name}.graphml")
    print(f"wrote {name}: {len(nodes):,} nodes, {len(edges):,} edges -> {out_dir}")


def report(G, label):
    comps = list(nx.weakly_connected_components(G))
    sizes = sorted((len(c) for c in comps), reverse=True)
    print(f"{label}: {len(G):,} nodes, {G.number_of_edges():,} edges, "
          f"{len(comps):,} disconnected pieces (largest {sizes[:5]})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tiles", type=int, default=4, help="grid is TILES x TILES (default 4)")
    p.add_argument("--out", default="output")
    p.add_argument("--dem", default=None, help="optional elevation GeoTIFF (EPSG:4326) for slope")
    p.add_argument("--bbox", type=float, nargs=4, default=SEATTLE_BBOX,
                   metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    a = p.parse_args()

    ox.settings.useful_tags_way = list(dict.fromkeys(ox.settings.useful_tags_way + BIKE_TAGS))
    ox.settings.log_console = False
    ox.settings.requests_timeout = 300

    out = Path(a.out)
    graphs = download_all_tiles(tuple(a.bbox), a.tiles, out / "tiles")
    G = finish_graph(merge_tiles(graphs), dem=a.dem)
    report(G, "all bikeable streets")
    export(G, out, "seattle_bike")

    # Existing bike infrastructure only (this is the "disjointed" network;
    # the full graph above is the pool of candidate links to add)
    facility_edges = [(u, v, k) for u, v, k, f in G.edges(keys=True, data="is_bike_facility") if f]
    B = G.edge_subgraph(facility_edges).copy()
    report(B, "bike facilities only")
    export(B, out, "seattle_bike_facilities")


if __name__ == "__main__":
    main()
