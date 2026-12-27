"""Compare estimated distances with a real road network, and write the app's mileage table.

The first versions of the app estimated road miles as straight-line miles x ROAD_FACTOR. This
script compares that estimate with the length of the fastest route along a road network, for every
pair of the app's cities. With --write-table it also saves the network miles as
loadboard/road_miles.json, which the app now uses for city-to-city distances.

    pip install -r requirements-analysis.txt pyshp scipy
    python scripts/distance_accuracy.py ne_10m_roads_north_america.shp --out distance_results
    python scripts/distance_accuracy.py ne_10m_roads_north_america.shp --write-table

Road data: Natural Earth 1:10m roads, North America supplement (public domain), from
https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_roads_north_america.zip
The network is generalised (small bends are smoothed), so its distances are a close reference,
not exact truck miles.
"""

import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import shapefile
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loadboard.geo import CITIES, ROAD_FACTOR, straight_miles  # noqa: E402

EARTH_RADIUS_MILES = 3958.8
# Assumed average speeds, used only to choose a realistic route (freeways first), not to report times.
SPEED_MPH = {"Freeway": 62, "Tollway": 62, "Primary": 52, "Secondary": 45, "Other Paved": 38}
MAX_GAP_MILES = 1.0  # line ends this close to another road are treated as connected


def unit_vectors(lonlat):
    lon, lat = np.radians(lonlat[:, 0]), np.radians(lonlat[:, 1])
    return np.c_[np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)]


def segment_miles(points):
    v = unit_vectors(points)
    chord = np.linalg.norm(v[1:] - v[:-1], axis=1)
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.clip(chord / 2, 0, 1))


def read_lines(path):
    """[(points, speed)] for every paved road in the US and Canada."""
    lines = []
    reader = shapefile.Reader(str(path), encoding="utf-8", encodingErrors="replace")
    for item in reader.iterShapeRecords():
        record = item.record.as_dict()
        if record["type"] not in SPEED_MPH or record["country"] not in ("United States", "Canada"):
            continue
        points = item.shape.points
        bounds = list(item.shape.parts) + [len(points)]
        for start, end in zip(bounds[:-1], bounds[1:]):
            if end - start >= 2:
                lines.append((np.round(np.array(points[start:end]), 4), SPEED_MPH[record["type"]]))
    return lines


def count_vertices(lines):
    seen = Counter()
    for points, _ in lines:
        seen.update(set(map(tuple, points)))
    return seen


def bridge_gaps(lines, seen):
    """Join each line end that touches nothing to the nearest point of another line, if it is close.

    The source data has small gaps, mostly at state borders. Without this step the only way from
    Chicago to Milwaukee would be a detour of several hundred miles.
    """
    vertices = np.vstack([p for p, _ in lines])
    owner = np.repeat(np.arange(len(lines)), [len(p) for p, _ in lines])
    ends, end_owner = [], []
    for number, (points, _) in enumerate(lines):
        for point in (points[0], points[-1]):
            if seen[tuple(point)] == 1:
                ends.append(point)
                end_owner.append(number)
    ends, end_owner = np.array(ends), np.array(end_owner)
    tree = cKDTree(unit_vectors(vertices))
    distance, index = tree.query(unit_vectors(ends), k=60,
                                 distance_upper_bound=MAX_GAP_MILES / EARTH_RADIUS_MILES)
    bridges = []
    for end, number, near_distance, near in zip(ends, end_owner, distance, index):
        for d, i in zip(near_distance, near):
            if not np.isfinite(d):
                break
            if owner[i] != number:
                bridges.append((tuple(end), tuple(vertices[i]), max(d * EARTH_RADIUS_MILES, 1e-3)))
                break
    return bridges


def build_graph(lines, seen, bridges, extra_splits=frozenset()):
    """Split lines where they meet, so each edge is a road between two junctions."""
    splits = set(extra_splits) | {b for _, b, _ in bridges}
    nodes, edges = {}, []
    for points, speed in lines:
        keys = list(map(tuple, points))
        miles = np.concatenate([[0], np.cumsum(segment_miles(points))])
        cuts = [i for i, k in enumerate(keys)
                if i in (0, len(keys) - 1) or seen[k] > 1 or k in splits]
        for a, b in zip(cuts[:-1], cuts[1:]):
            u, v = nodes.setdefault(keys[a], len(nodes)), nodes.setdefault(keys[b], len(nodes))
            length = miles[b] - miles[a]
            if u != v and length > 0:
                edges.append((u, v, length, length / speed))
    for a, b, length in bridges:
        edges.append((nodes[a], nodes[b], length, length / SPEED_MPH["Other Paved"]))
    return nodes, np.array(edges)


def shortest_edges(edges):
    """One edge per pair of junctions: the fastest one."""
    lo = np.minimum(edges[:, 0], edges[:, 1]).astype(np.int64)
    hi = np.maximum(edges[:, 0], edges[:, 1]).astype(np.int64)
    order = np.lexsort((edges[:, 3], hi, lo))
    lo, hi, miles, hours = lo[order], hi[order], edges[order, 2], edges[order, 3]
    first = np.ones(len(lo), bool)
    first[1:] = (lo[1:] != lo[:-1]) | (hi[1:] != hi[:-1])
    return lo[first], hi[first], miles[first], hours[first]


def network_miles(path):
    lines = read_lines(path)
    seen = count_vertices(lines)
    bridges = bridge_gaps(lines, seen)
    nodes, edges = build_graph(lines, seen, bridges)
    lo, hi, _, hours = shortest_edges(edges)
    size = len(nodes)
    _, label = connected_components(csr_matrix((hours, (lo, hi)), shape=(size, size)), directed=False)
    main = np.bincount(label).argmax()

    # Put each city on the nearest road point of the connected network, then split the road there.
    connected = [p for p, _ in lines if label[nodes[tuple(p[0])]] == main]
    vertices = np.unique(np.vstack(connected), axis=0)
    cities = np.array([(lon, lat) for _, _, lat, lon in CITIES])
    snap, nearest = cKDTree(unit_vectors(vertices)).query(unit_vectors(cities))
    snap_miles = snap * EARTH_RADIUS_MILES
    points = [tuple(vertices[i]) for i in nearest]
    nodes, edges = build_graph(lines, seen, bridges, frozenset(points))
    lo, hi, miles, hours = shortest_edges(edges)
    size = len(nodes)
    graph = csr_matrix((hours, (lo, hi)), shape=(size, size))
    source = np.array([nodes[p] for p in points])
    _, previous = dijkstra(graph, directed=False, indices=source, return_predecessors=True)

    length = {}
    for u, v, m in zip(lo.tolist(), hi.tolist(), miles.tolist()):
        length[(u, v)] = m
    count = len(CITIES)
    result = np.full((count, count), np.nan)
    for s in range(count):
        back = previous[s]
        for t in range(s + 1, count):
            node, total = int(source[t]), 0.0
            while node != source[s] and back[node] >= 0:
                parent = int(back[node])
                total += length[(min(node, parent), max(node, parent))]
                node = parent
            if node == source[s]:
                result[s, t] = result[t, s] = total + snap_miles[s] + snap_miles[t]
    print(f"Road network: {len(lines):,} lines, {size:,} junctions, {len(bridges):,} small gaps joined, "
          f"{(label == main).mean():.1%} connected. City to nearest road: median "
          f"{np.median(snap_miles):.1f} mi, max {snap_miles.max():.1f} mi.")
    return result


def summarise(rows, low, high):
    chosen = [r for r in rows if low <= r["road_miles"] < high]
    error = np.array([r["error_pct"] for r in chosen])
    return {
        "range": f"{low}-{high}", "pairs": len(chosen), "mean_error": error.mean(),
        "mean_abs_error": np.abs(error).mean(), "within_5": (np.abs(error) <= 5).mean() * 100,
        "within_10": (np.abs(error) <= 10).mean() * 100, "p90_abs": np.percentile(np.abs(error), 90),
    }


def write_table(road, path):
    """Lower-triangular table: miles[i][j] for j < i, in the order of `cities`."""
    rows = []
    for i, (_, _, lat_a, lon_a) in enumerate(CITIES):
        row = []
        for j in range(i):
            straight = straight_miles(lat_a, lon_a, CITIES[j][2], CITIES[j][3])
            # A road cannot be shorter than the straight line; the smoothed network can be, by a mile.
            row.append(max(round(float(road[i, j])), math.ceil(straight)))
        rows.append(row)
    lines = ",\n".join("  " + json.dumps(row, separators=(",", ":")) for row in rows)
    cities = json.dumps([f"{city}, {state}" for city, state, _, _ in CITIES])
    path.write_text(
        '{"source": "Fastest route on Natural Earth 1:10m roads 4.1 (public domain), '
        'scripts/distance_accuracy.py",\n'
        f'"cities": {cities},\n"miles": [\n{lines}\n]}}\n', encoding="utf-8")
    print(f"Wrote {sum(map(len, rows)):,} distances to {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("shapefile")
    parser.add_argument("--out", default="distance_results")
    parser.add_argument("--write-table", action="store_true", help="update loadboard/road_miles.json")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    road = network_miles(args.shapefile)
    if args.write_table:
        write_table(road, Path(__file__).resolve().parent.parent / "loadboard" / "road_miles.json")
    rows = []
    for i, (city_a, state_a, lat_a, lon_a) in enumerate(CITIES):
        for j in range(i + 1, len(CITIES)):
            city_b, state_b, lat_b, lon_b = CITIES[j]
            if np.isnan(road[i, j]) or road[i, j] < 25:
                continue
            straight = straight_miles(lat_a, lon_a, lat_b, lon_b)
            estimate = straight * ROAD_FACTOR
            rows.append({
                "from": f"{city_a}, {state_a}", "to": f"{city_b}, {state_b}",
                "straight_miles": round(straight, 1), "estimate_miles": round(estimate, 1),
                "road_miles": round(road[i, j], 1), "ratio": round(road[i, j] / straight, 3),
                "error_pct": round((estimate / road[i, j] - 1) * 100, 1),
            })
    with open(out / "pairs.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{'Road miles':>12} {'Pairs':>6} {'Mean error':>11} {'Mean abs.':>10} {'<=5%':>6} {'<=10%':>6} {'90th pct':>9}")
    for low, high in ((25, 300), (300, 1000), (1000, 2000), (2000, 4000), (25, 4000)):
        s = summarise(rows, low, high)
        print(f"{s['range']:>12} {s['pairs']:>6} {s['mean_error']:>+10.1f}% {s['mean_abs_error']:>9.1f}% "
              f"{s['within_5']:>5.0f}% {s['within_10']:>5.0f}% {s['p90_abs']:>8.1f}%")
    ratio = np.array([r["ratio"] for r in rows])
    print(f"\nRoad / straight-line ratio: median {np.median(ratio):.3f}, mean {ratio.mean():.3f} "
          f"(ROAD_FACTOR is {ROAD_FACTOR})")
    print("\nLargest under-estimates (road much longer than estimated):")
    for r in sorted(rows, key=lambda r: r["error_pct"])[:8]:
        print(f"  {r['from']} - {r['to']}: estimate {r['estimate_miles']:.0f}, road {r['road_miles']:.0f} ({r['error_pct']:+.0f}%)")
    print("Largest over-estimates:")
    for r in sorted(rows, key=lambda r: -r["error_pct"])[:5]:
        print(f"  {r['from']} - {r['to']}: estimate {r['estimate_miles']:.0f}, road {r['road_miles']:.0f} ({r['error_pct']:+.0f}%)")


if __name__ == "__main__":
    main()
