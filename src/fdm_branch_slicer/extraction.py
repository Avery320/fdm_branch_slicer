"""Extract internal channel centerlines from open pipe-like STL surfaces.

The current pipeline assumes the STL describes the *inner channel boundary* of
an open pipe-like model. The algorithm is intentionally conservative:

1. Detect boundary loops and treat them as open ports.
2. Cap each port to create a closed lumen volume.
3. Voxelize the lumen and run 3D skeletonization.
4. Convert the skeleton voxels into a graph.
5. Keep only the centerline tree that connects detected ports.
6. Compress the tree into graph nodes and branch edges.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from skimage.morphology import skeletonize
from trimesh.repair import fix_normals

from .models import ChannelEdge
from .models import ChannelGraph
from .models import ChannelNode
from .models import ChannelPort
from .models import VoxelIndex
from .models import WorldPoint

VOXEL_CENTERLINE_ALGORITHM = "voxel_lee"
VOXEL_SKELETONIZATION_METHOD = "lee"
DEFAULT_PITCH_DIVISOR = 30.0


@dataclass(slots=True)
class _BoundaryLoop:
    """One cyclic and approximately planar boundary component."""

    vertices: tuple[int, ...]
    centroid: WorldPoint
    normal: WorldPoint


@dataclass(slots=True)
class _CompressedGraph:
    """Intermediate graph after collapsing raw skeleton chains."""

    nodes: dict[int, ChannelNode]
    edges: list[ChannelEdge]


class ChannelExtractionError(RuntimeError):
    """Raised when internal channel extraction fails."""


def extract_channel_graph_from_stl(
    stl_path: str | Path,
    *,
    pitch: float | None = None,
    pitch_divisor: float = DEFAULT_PITCH_DIVISOR,
) -> ChannelGraph:
    """Extract an internal channel centerline graph from an open STL surface.

    Expected input:
    - The STL describes the internal channel boundary.
    - Each open end of the channel appears as one boundary loop.
    """

    path = Path(stl_path)
    # Load and validate the triangulated surface before doing any topology work.
    mesh = _load_trimesh(path)
    # Ports are inferred from mesh boundary loops, not from any external metadata.
    loops, ignored_boundary_components = _detect_boundary_loops(mesh)
    if len(loops) < 2:
        raise ChannelExtractionError(
            "Expected at least two open boundary loops for a pipe/channel model."
        )

    ports = _build_ports(loops)
    # Cap the open ends so the lumen can be treated as a closed solid volume.
    capped = _cap_boundary_loops(mesh, loops)
    voxel_pitch = pitch or _default_pitch(capped, pitch_divisor)
    solid = capped.voxelized(pitch=voxel_pitch).fill()
    matrix = np.asarray(solid.matrix, dtype=bool)
    if not matrix.any():
        raise ChannelExtractionError("Voxelized lumen volume is empty.")

    # Skeletonization is run on the lumen volume, not on the pipe wall material.
    skeleton = skeletonize(matrix, method=VOXEL_SKELETONIZATION_METHOD)
    raw_graph = _build_voxel_graph(skeleton)
    if raw_graph.number_of_nodes() == 0:
        raise ChannelExtractionError("Skeletonization produced no voxels.")

    # Noise can create tiny detached fragments, so only the largest component survives.
    raw_graph = _largest_component(raw_graph)
    # Each detected port is anchored to one unique skeleton seed.
    seed_lookup = _assign_port_seeds(raw_graph, solid, ports)
    # The extracted tree is constrained to paths that connect ports through the skeleton.
    centerline_tree = _build_port_tree(raw_graph, seed_lookup, ports)
    # Finally compress voxel chains into graph nodes and branch edges.
    compressed = _compress_centerline_tree(centerline_tree, solid, ports, seed_lookup)

    return ChannelGraph(
        algorithm=VOXEL_CENTERLINE_ALGORITHM,
        ports=ports,
        nodes=compressed.nodes,
        edges=compressed.edges,
        pitch=voxel_pitch,
        source_watertight=bool(mesh.is_watertight),
        capped_watertight=bool(capped.is_watertight),
        ignored_boundary_components=ignored_boundary_components,
        voxel_shape=tuple(int(value) for value in solid.shape),
        skeleton_voxel_count=raw_graph.number_of_nodes(),
    )


def _load_trimesh(stl_path: Path) -> trimesh.Trimesh:
    """Load an STL file as a single triangle mesh and validate basic geometry."""

    if not stl_path.exists():
        raise FileNotFoundError(f"STL file not found: {stl_path}")

    mesh = trimesh.load(stl_path, force="mesh")
    if not isinstance(mesh, trimesh.Trimesh):
        raise ChannelExtractionError(f"Unsupported STL geometry type: {type(mesh)!r}")
    if mesh.vertices.size == 0 or mesh.faces.size == 0:
        raise ChannelExtractionError("Loaded STL mesh is empty.")
    return mesh


def _detect_boundary_loops(mesh: trimesh.Trimesh) -> tuple[list[_BoundaryLoop], int]:
    """Return cyclic planar boundary components that can be treated as ports."""

    unique_edges = mesh.edges_unique
    edge_inverse = mesh.edges_unique_inverse
    edge_counts = np.bincount(edge_inverse, minlength=len(unique_edges))
    boundary_edges = unique_edges[edge_counts == 1]
    if len(boundary_edges) == 0:
        raise ChannelExtractionError("No open boundary loops were detected in the STL mesh.")

    boundary_graph = nx.Graph()
    boundary_graph.add_edges_from(tuple(map(int, edge)) for edge in boundary_edges.tolist())
    loops: list[_BoundaryLoop] = []
    ignored_components = 0

    for component in nx.connected_components(boundary_graph):
        subgraph = boundary_graph.subgraph(component).copy()
        # A valid port boundary should be a clean cycle, so every node must have degree 2.
        if any(subgraph.degree[node] != 2 for node in subgraph.nodes):
            ignored_components += 1
            continue

        ordered_vertices = _order_boundary_cycle(subgraph)
        points = np.asarray(mesh.vertices[np.asarray(ordered_vertices, dtype=int)], dtype=float)
        # Highly non-planar boundaries are usually damaged mesh seams, not usable ports.
        if _planarity_ratio(points) > 0.05:
            ignored_components += 1
            continue

        centroid = tuple(float(value) for value in points.mean(axis=0))
        normal = _fit_plane_normal(points)
        loops.append(
            _BoundaryLoop(
                vertices=tuple(ordered_vertices),
                centroid=centroid,
                normal=normal,
            )
        )

    loops.sort(key=lambda loop: loop.centroid[2])
    return loops, ignored_components


def _order_boundary_cycle(subgraph: nx.Graph) -> list[int]:
    """Order one degree-2 boundary component into a walkable vertex cycle."""

    start = min(subgraph.nodes)
    loop = [start]
    previous: int | None = None
    current = start

    while True:
        neighbors = sorted(subgraph.neighbors(current))
        next_candidates = [neighbor for neighbor in neighbors if neighbor != previous]
        if not next_candidates:
            break
        next_vertex = next_candidates[0]
        if next_vertex == start:
            break
        loop.append(next_vertex)
        previous, current = current, next_vertex

    return loop


def _fit_plane_normal(points: np.ndarray) -> WorldPoint:
    """Estimate the boundary loop normal from a least-squares best-fit plane."""

    centered = points - points.mean(axis=0, keepdims=True)
    _, _, vh = np.linalg.svd(centered, full_matrices=False)
    normal = vh[-1]
    normal = normal / np.linalg.norm(normal)
    return tuple(float(value) for value in normal)


def _planarity_ratio(points: np.ndarray) -> float:
    """Measure how thick a point cloud is relative to its dominant span."""

    centered = points - points.mean(axis=0, keepdims=True)
    _, singular_values, _ = np.linalg.svd(centered, full_matrices=False)
    if singular_values[0] == 0:
        return 0.0
    return float(singular_values[-1] / singular_values[0])


def _build_ports(loops: list[_BoundaryLoop]) -> dict[int, ChannelPort]:
    """Convert raw boundary loops into public port records."""

    return {
        index: ChannelPort(
            key=index,
            centroid=loop.centroid,
            normal=loop.normal,
            boundary_vertex_count=len(loop.vertices),
        )
        for index, loop in enumerate(loops)
    }


def _cap_boundary_loops(mesh: trimesh.Trimesh, loops: list[_BoundaryLoop]) -> trimesh.Trimesh:
    """Close each detected port with a centroid fan so the lumen becomes watertight."""

    vertices = mesh.vertices.tolist()
    faces = mesh.faces.tolist()

    for loop in loops:
        centroid_index = len(vertices)
        vertices.append(list(loop.centroid))
        for index, start in enumerate(loop.vertices):
            end = loop.vertices[(index + 1) % len(loop.vertices)]
            faces.append([start, end, centroid_index])

    capped = trimesh.Trimesh(vertices=np.asarray(vertices), faces=np.asarray(faces), process=False)
    fix_normals(capped)
    return capped


def _default_pitch(mesh: trimesh.Trimesh, pitch_divisor: float) -> float:
    """Derive the voxel pitch from the largest model extent."""

    if pitch_divisor <= 0:
        raise ChannelExtractionError("Pitch divisor must be positive.")

    extent = float(np.max(mesh.extents))
    if extent <= 0:
        raise ChannelExtractionError("Mesh extent must be positive.")
    return extent / pitch_divisor


def _build_voxel_graph(skeleton: np.ndarray) -> nx.Graph:
    """Convert skeleton voxels into a 26-neighborhood undirected graph."""

    graph = nx.Graph()
    coords = np.argwhere(skeleton)
    if coords.size == 0:
        return graph

    voxel_set = {tuple(int(value) for value in coord) for coord in coords}
    offsets = [
        (dx, dy, dz)
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        for dz in (-1, 0, 1)
        if (dx, dy, dz) != (0, 0, 0)
    ]

    graph.add_nodes_from(voxel_set)
    for x, y, z in voxel_set:
        for dx, dy, dz in offsets:
            neighbor = (x + dx, y + dy, z + dz)
            if neighbor not in voxel_set or neighbor <= (x, y, z):
                continue
            graph.add_edge((x, y, z), neighbor)
    return graph


def _largest_component(graph: nx.Graph) -> nx.Graph:
    """Keep the largest connected skeleton component."""

    if graph.number_of_nodes() == 0:
        return graph
    component = max(nx.connected_components(graph), key=len)
    return graph.subgraph(component).copy()


def _assign_port_seeds(
    graph: nx.Graph,
    solid: trimesh.voxel.VoxelGrid,
    ports: dict[int, ChannelPort],
) -> dict[int, VoxelIndex]:
    """Assign each port a unique nearby skeleton voxel as its seed."""

    skeleton_voxels = tuple(graph.nodes)
    skeleton_points = np.asarray(_indices_to_world_points(solid, skeleton_voxels), dtype=float)
    tree = cKDTree(skeleton_points)
    seed_lookup: dict[int, VoxelIndex] = {}
    used: set[VoxelIndex] = set()

    for port_key, port in ports.items():
        # Query several nearby voxels so multiple ports can still receive unique seeds.
        candidate_count = min(max(len(skeleton_voxels), 1), 12)
        _, candidate_indices = tree.query(np.asarray(port.centroid, dtype=float), k=candidate_count)
        selected_voxel = _select_unused_candidate(
            skeleton_voxels,
            np.atleast_1d(candidate_indices).tolist(),
            used,
        )
        if selected_voxel is None:
            raise ChannelExtractionError("Could not assign a unique skeleton seed to each port.")
        used.add(selected_voxel)
        seed_lookup[port_key] = selected_voxel

    return seed_lookup


def _select_unused_candidate(
    skeleton_voxels: tuple[VoxelIndex, ...],
    candidate_indices: list[int],
    used: set[VoxelIndex],
) -> VoxelIndex | None:
    """Pick the first candidate voxel that has not already been used by another port."""

    for candidate_index in candidate_indices:
        voxel = skeleton_voxels[int(candidate_index)]
        if voxel in used:
            continue
        return voxel
    return None


def _build_port_tree(
    raw_graph: nx.Graph,
    seed_lookup: dict[int, VoxelIndex],
    ports: dict[int, ChannelPort],
) -> nx.Graph:
    """Build the union of shortest skeleton paths from the root port to all ports."""

    # The current root heuristic uses the lowest-Z port as the main inlet/root.
    root_port_key = min(ports, key=lambda key: ports[key].centroid[2])
    root_seed = seed_lookup[root_port_key]
    shortest_paths = nx.single_source_dijkstra_path(
        raw_graph,
        root_seed,
        weight=_grid_distance_between_nodes,
    )

    tree = nx.Graph()
    for seed in seed_lookup.values():
        if seed not in shortest_paths:
            raise ChannelExtractionError("A detected port seed is disconnected from the skeleton.")
        nx.add_path(tree, shortest_paths[seed])

    return tree


def _compress_centerline_tree(
    graph: nx.Graph,
    solid: trimesh.voxel.VoxelGrid,
    ports: dict[int, ChannelPort],
    seed_lookup: dict[int, VoxelIndex],
) -> _CompressedGraph:
    """Collapse the voxel tree into graph nodes and polyline edges."""

    if graph.number_of_nodes() == 0:
        raise ChannelExtractionError("Cannot compress an empty centerline tree.")

    port_seed_to_key = {seed: port_key for port_key, seed in seed_lookup.items()}
    # Keypoints are branch ends, junctions, and any voxel that has been assigned to a port.
    keypoints = {node for node in graph.nodes if graph.degree[node] != 2 or node in port_seed_to_key}
    components = list(nx.connected_components(graph.subgraph(keypoints)))

    node_lookup: dict[VoxelIndex, int] = {}
    nodes: dict[int, ChannelNode] = {}
    for node_id, component in enumerate(components):
        component_voxels = tuple(sorted(component))
        for voxel in component_voxels:
            node_lookup[voxel] = node_id
        nodes[node_id] = _build_channel_node(
            node_id=node_id,
            component_voxels=component_voxels,
            graph=graph,
            solid=solid,
            ports=ports,
            port_seed_to_key=port_seed_to_key,
        )

    edges = _build_channel_edges(graph, solid, nodes, components, node_lookup)
    return _CompressedGraph(nodes=nodes, edges=edges)


def _build_channel_node(
    *,
    node_id: int,
    component_voxels: tuple[VoxelIndex, ...],
    graph: nx.Graph,
    solid: trimesh.voxel.VoxelGrid,
    ports: dict[int, ChannelPort],
    port_seed_to_key: dict[VoxelIndex, int],
) -> ChannelNode:
    """Build one compressed node and classify it as port, junction, or isolated."""

    port_keys = sorted(
        {
            port_seed_to_key[voxel]
            for voxel in component_voxels
            if voxel in port_seed_to_key
        }
    )
    if len(port_keys) > 1:
        raise ChannelExtractionError("Multiple ports collapsed into one graph node.")

    if port_keys:
        port_key = port_keys[0]
        # Port nodes are pinned to the original port centroid for cleaner display/output.
        return ChannelNode(
            key=node_id,
            kind="port",
            point=ports[port_key].centroid,
            voxels=component_voxels,
            port_key=port_key,
        )

    world_points = _indices_to_world_points(solid, component_voxels)
    point_array = np.asarray(world_points, dtype=float)
    point = tuple(float(value) for value in point_array.mean(axis=0))
    neighbor_count = len(
        {
            neighbor
            for voxel in component_voxels
            for neighbor in graph.neighbors(voxel)
            if neighbor not in component_voxels
        }
    )
    return ChannelNode(
        key=node_id,
        kind="junction" if neighbor_count >= 3 else "isolated",
        point=point,
        voxels=component_voxels,
        port_key=None,
    )


def _build_channel_edges(
    graph: nx.Graph,
    solid: trimesh.voxel.VoxelGrid,
    nodes: dict[int, ChannelNode],
    components: list[set[VoxelIndex]],
    node_lookup: dict[VoxelIndex, int],
) -> list[ChannelEdge]:
    """Trace every compressed edge between node components."""

    visited_raw_edges: set[frozenset[VoxelIndex]] = set()
    edges: list[ChannelEdge] = []

    for start_node_id, component in enumerate(components):
        for voxel in component:
            for neighbor in graph.neighbors(voxel):
                raw_edge = frozenset((voxel, neighbor))
                if raw_edge in visited_raw_edges:
                    continue
                if neighbor in component:
                    visited_raw_edges.add(raw_edge)
                    continue

                path, visited_path_edges, end_node_id = _trace_edge_path(
                    graph=graph,
                    start=voxel,
                    next_voxel=neighbor,
                    node_lookup=node_lookup,
                )
                visited_raw_edges.update(visited_path_edges)
                if end_node_id is None or end_node_id == start_node_id:
                    continue

                world_points = list(_indices_to_world_points(solid, tuple(path)))
                # Replace the first/last voxel sample by the compressed node positions.
                world_points[0] = nodes[start_node_id].point
                world_points[-1] = nodes[end_node_id].point
                edges.append(
                    ChannelEdge(
                        key=len(edges),
                        start=start_node_id,
                        end=end_node_id,
                        length=_polyline_length(world_points),
                        points=tuple(world_points),
                        voxels=tuple(path),
                    )
                )

    return edges


def _trace_edge_path(
    *,
    graph: nx.Graph,
    start: VoxelIndex,
    next_voxel: VoxelIndex,
    node_lookup: dict[VoxelIndex, int],
) -> tuple[list[VoxelIndex], list[frozenset[VoxelIndex]], int | None]:
    """Walk a degree-2 voxel chain until the next compressed node is reached."""

    path = [start, next_voxel]
    visited_path_edges = [frozenset((start, next_voxel))]
    previous = start
    current = next_voxel

    while current not in node_lookup:
        next_nodes = [candidate for candidate in graph.neighbors(current) if candidate != previous]
        if not next_nodes:
            return path, visited_path_edges, None
        if len(next_nodes) != 1:
            raise ChannelExtractionError(
                "Encountered an unexpected non-tree branch while compressing the centerline."
            )
        next_node = next_nodes[0]
        visited_path_edges.append(frozenset((current, next_node)))
        path.append(next_node)
        previous, current = current, next_node

    return path, visited_path_edges, node_lookup[current]


def _indices_to_world_points(
    solid: trimesh.voxel.VoxelGrid,
    indices: tuple[VoxelIndex, ...] | list[VoxelIndex],
) -> tuple[WorldPoint, ...]:
    """Map voxel indices back into model/world coordinates."""

    array = np.asarray(indices, dtype=int)
    points = np.asarray(solid.indices_to_points(array), dtype=float)
    return tuple(tuple(float(value) for value in point) for point in points)


def _grid_distance(a: VoxelIndex, b: VoxelIndex) -> float:
    """Return the Euclidean distance between two voxel indices."""

    delta = np.asarray(b, dtype=float) - np.asarray(a, dtype=float)
    return float(np.linalg.norm(delta))


def _grid_distance_between_nodes(a: VoxelIndex, b: VoxelIndex, _: dict[str, float]) -> float:
    """Adapter so NetworkX can use voxel distances as edge weights."""

    return _grid_distance(a, b)


def _polyline_length(points: list[WorldPoint]) -> float:
    """Compute the cumulative length of a sampled centerline polyline."""

    if len(points) < 2:
        return 0.0
    array = np.asarray(points, dtype=float)
    deltas = np.diff(array, axis=0)
    return float(np.linalg.norm(deltas, axis=1).sum())
