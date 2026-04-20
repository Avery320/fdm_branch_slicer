"""Data structures for internal channel centerline extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AlgorithmName = Literal["voxel_lee"]
VoxelIndex = tuple[int, int, int]
WorldPoint = tuple[float, float, float]
NodeKind = Literal["port", "junction", "isolated"]


@dataclass(slots=True)
class ChannelPort:
    """A detected open port on the channel surface."""

    key: int
    centroid: WorldPoint
    normal: WorldPoint
    boundary_vertex_count: int


@dataclass(slots=True)
class ChannelNode:
    """A compressed node in the extracted centerline graph."""

    key: int
    kind: NodeKind
    point: WorldPoint
    voxels: tuple[VoxelIndex, ...]
    port_key: int | None = None


@dataclass(slots=True)
class ChannelEdge:
    """A centerline branch between two channel nodes."""

    key: int
    start: int
    end: int
    length: float
    points: tuple[WorldPoint, ...]
    voxels: tuple[VoxelIndex, ...]


@dataclass(slots=True)
class ChannelGraph:
    """Centerline graph extracted by the project's `voxel_lee` pipeline."""

    algorithm: AlgorithmName
    ports: dict[int, ChannelPort]
    nodes: dict[int, ChannelNode]
    edges: list[ChannelEdge]
    pitch: float
    source_watertight: bool
    capped_watertight: bool
    ignored_boundary_components: int
    voxel_shape: tuple[int, int, int]
    skeleton_voxel_count: int

    @property
    def port_nodes(self) -> list[ChannelNode]:
        """Return compressed nodes that correspond to detected ports."""

        return [node for node in self.nodes.values() if node.kind == "port"]

    @property
    def junction_nodes(self) -> list[ChannelNode]:
        """Return compressed nodes that behave as branch junctions."""

        return [node for node in self.nodes.values() if node.kind == "junction"]

    @property
    def isolated_nodes(self) -> list[ChannelNode]:
        """Return compressed nodes that are neither ports nor branch junctions."""

        return [node for node in self.nodes.values() if node.kind == "isolated"]

    @property
    def branch_count(self) -> int:
        """Return the number of compressed branch edges."""

        return len(self.edges)

    def summary(self) -> dict[str, str | int | float | bool | tuple[int, int, int]]:
        """Return a CLI-friendly summary of the extracted graph and voxelization."""

        return {
            "algorithm": self.algorithm,
            "port_count": len(self.ports),
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "port_node_count": len(self.port_nodes),
            "junction_count": len(self.junction_nodes),
            "isolated_count": len(self.isolated_nodes),
            "pitch": self.pitch,
            "source_watertight": self.source_watertight,
            "capped_watertight": self.capped_watertight,
            "ignored_boundary_components": self.ignored_boundary_components,
            "voxel_shape": self.voxel_shape,
            "skeleton_voxels": self.skeleton_voxel_count,
        }
