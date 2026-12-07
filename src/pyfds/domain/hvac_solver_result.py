"""Result types of the HVAC network solver (see ``hvac_solver``)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class DuctFlowResult:
    duct_name: str
    flow_rate: float          # m³/s (positive = node1→node2)
    velocity: float           # m/s
    pressure_drop: float      # Pa (across duct, signed)
    reynolds: float
    friction_factor: float


@dataclass
class NodePressureResult:
    node_name: str
    pressure: float           # Pa (gauge)
    is_ambient: bool


@dataclass
class NetworkSolveResult:
    ducts: List[DuctFlowResult] = field(default_factory=list)
    nodes: List[NodePressureResult] = field(default_factory=list)
    converged: bool = False
    iterations: int = 0
    max_imbalance: float = float("inf")
    warnings: List[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            f"HVAC Network Solve: {'CONVERGED' if self.converged else 'NOT CONVERGED'} "
            f"in {self.iterations} iterations  (max_imbalance={self.max_imbalance:.4g} m³/s)",
            "",
            f"{'Duct':<20} {'Flow(m³/s)':>12} {'Vel(m/s)':>10} {'ΔP(Pa)':>10}",
            "-" * 54,
        ]
        for dr in self.ducts:
            lines.append(
                f"{dr.duct_name:<20} {dr.flow_rate:>12.4f} {dr.velocity:>10.3f} "
                f"{dr.pressure_drop:>10.2f}"
            )
        lines += [
            "",
            f"{'Node':<20} {'Pressure(Pa)':>14} {'Ambient':>8}",
            "-" * 44,
        ]
        for nr in self.nodes:
            amb = "YES" if nr.is_ambient else ""
            lines.append(f"{nr.node_name:<20} {nr.pressure:>14.2f} {amb:>8}")
        if self.warnings:
            lines += ["", "Warnings:"]
            lines += [f"  ! {w}" for w in self.warnings]
        return "\n".join(lines)

    def duct(self, name: str) -> Optional[DuctFlowResult]:
        return next((d for d in self.ducts if d.duct_name == name), None)

    def node(self, name: str) -> Optional[NodePressureResult]:
        return next((n for n in self.nodes if n.node_name == name), None)
