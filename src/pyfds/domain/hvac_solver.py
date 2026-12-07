"""
FireTwins HVAC Network Flow Solver
================================
Linearised duct-network pressure/flow solver for pre-run HVAC diagnostics.

Uses a nodal (node-pressure) Newton solution of the duct network:
  - Each duct obeys the quadratic resistance law:  ΔP = R × Q |Q|
  - Fan pressure is treated as a negative resistance (source term)
  - The node pressures are solved with a damped Newton method until the largest node flow imbalance (mass conservation) < tolerance

This solver is purely diagnostic: it does **not** replace FDS's own
built-in HVAC solver (which runs inside the simulation).  Use it to:
  - Verify duct network connectivity
  - Estimate initial flow rates for design
  - Detect balance issues before submitting to FDS

Usage::

    from pyfds.domain.hvac_solver import HvacNetworkSolver

    solver  = HvacNetworkSolver(project)
    result  = solver.solve()
    print(result.summary())
"""
from __future__ import annotations

import logging
import math

import numpy as np
from typing import Any, Dict, List, Set, Tuple

from pyfds.domain.hvac_solver_result import DuctFlowResult, NetworkSolveResult, NodePressureResult

logger = logging.getLogger(__name__)

# Air properties at 20 °C
_RHO_AIR = 1.2          # kg/m³
_NU_AIR  = 1.5e-5       # m²/s
_SMOOTH  = 0.0001       # default roughness (m)


class HvacNetworkSolver:
    """
    Solve a pyfds HVAC duct network for steady-state pressure and flow.

    Parameters
    ----------
    project : FdsProject
        The project whose ``hvac_nodes``, ``hvac_ducts``, and ``fans``
        collections define the network.
    rho : float
        Air density in kg/m³ (default 1.2).
    max_iter : int
        Maximum Hardy-Cross iterations.
    tol : float
        Convergence tolerance: maximum allowed node flow imbalance (m³/s).
    """

    def __init__(
        self,
        project: Any,
        rho: float = _RHO_AIR,
        max_iter: int = 200,
        tol: float = 1e-5,
    ) -> None:
        self._project  = project
        self._rho      = rho
        self._max_iter = max_iter
        self._tol      = tol

    # ── Public API ────────────────────────────────────────────────────────────

    def solve(self) -> NetworkSolveResult:
        """Run the network solver and return a ``NetworkSolveResult``."""
        p = self._project
        result = NetworkSolveResult()

        nodes  = {n.name: n for n in p.hvac_nodes}
        ducts  = list(p.hvac_ducts)
        fans   = {d: f for f in p.fans for d in (f.duct_id, *getattr(f, "more_duct_ids", ()))}

        if not nodes or not ducts:
            result.warnings.append("No HVAC nodes or ducts defined.")
            result.converged = True
            result.iterations = 0
            return result

        # Check at least one ambient node
        ambient = [n for n in p.hvac_nodes if n.ambient]
        if not ambient:
            result.warnings.append(
                "No AMBIENT node found — network may not converge. "
                "Set at least one &NODE AMBIENT=.TRUE."
            )

        # Build index
        node_names  = list(nodes.keys())
        node_idx    = {nm: i for i, nm in enumerate(node_names)}
        n_ducts     = len(ducts)

        # Compute duct resistance coefficients  R  so that  ΔP = R × Q |Q|
        R, areas = self._compute_resistances(ducts)

        # Node-pressure (nodal) Newton solution: unknowns are the node pressures, every duct gives Q from the pressure
        # difference across it (plus its fan), and the equations are mass conservation at each node.
        links = [(node_idx.get(d.node_id_1), node_idx.get(d.node_id_2)) for d in ducts]
        n_nodes = len(node_names)
        fixed = {node_idx[n.name] for n in ambient}
        for comp_first in self._components_without_fixed(n_nodes, links, fixed):
            fixed.add(comp_first)                     # no ambient in this part: pin one node so the system is solvable
            result.warnings.append(f"Node {node_names[comp_first]!r}: its part of the network has no AMBIENT node; "
                                   "its pressure is relative to this node.")
        free = [i for i in range(n_nodes) if i not in fixed]
        P = np.zeros(n_nodes)
        Q = [0.0] * len(ducts)
        fan_dp: Dict[int, float] = {}

        def flows(P):
            """Duct flows, their derivatives with respect to the pressure difference, and the node imbalances."""
            F = np.zeros(n_nodes)
            slopes = [0.0] * len(ducts)
            for di, (n1, n2) in enumerate(links):
                if n1 is None or n2 is None:
                    Q[di] = 0.0
                    continue
                fan = fans.get(ducts[di].name)
                Q[di], slopes[di] = self._duct_flow(R[di], P[n1] - P[n2], fan)
                fan_dp[di] = self._fan_pressure(fan, Q[di]) if fan is not None else 0.0
                F[n1] -= Q[di]
                F[n2] += Q[di]
            return F, slopes

        F, slopes = flows(P)
        for iteration in range(self._max_iter):
            imbalance = float(np.max(np.abs(F[free]))) if free else 0.0
            result.iterations = iteration
            result.max_imbalance = imbalance
            if imbalance < self._tol:
                result.converged = True
                break
            J = np.zeros((n_nodes, n_nodes))
            for di, (n1, n2) in enumerate(links):
                if n1 is None or n2 is None:
                    continue
                k = slopes[di]
                J[n1, n1] -= k; J[n1, n2] += k
                J[n2, n1] += k; J[n2, n2] -= k
            Juu = J[np.ix_(free, free)]
            try:
                step = np.linalg.solve(Juu, -F[free])
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(Juu, -F[free], rcond=None)[0]
            for alpha in (1.0, 0.5, 0.25, 0.1, 0.03):         # backtrack until the imbalance goes down
                trial = P.copy()
                trial[free] += alpha * step
                F_try, slopes_try = flows(trial)
                if float(np.max(np.abs(F_try[free]))) < imbalance:
                    break
            P, F, slopes = trial, F_try, slopes_try
        else:
            result.iterations = self._max_iter
            result.max_imbalance = float(np.max(np.abs(F[free]))) if free else 0.0
            result.converged = result.max_imbalance < self._tol
        F, slopes = flows(P)                                   # flows and fan pressures that belong to the final P

        if not result.converged:
            result.warnings.append(
                f"Solver did not converge after {self._max_iter} iterations "
                f"(residual={result.max_imbalance:.3e}). Results are approximate."
            )

        pressures = {nm: float(P[i]) for nm, i in node_idx.items()}

        # Assemble result
        for di, duct in enumerate(ducts):
            q = Q[di]
            area = areas[di]
            vel = abs(q) / area if area > 0 else 0.0
            dp = R[di] * q * abs(q)
            re = vel * (duct.diameter or 0.5) / _NU_AIR
            f = self._friction_factor(re, duct.roughness or _SMOOTH, duct.diameter or 0.5)
            result.ducts.append(DuctFlowResult(
                duct_name=duct.name,
                flow_rate=q,
                velocity=vel,
                pressure_drop=dp,
                reynolds=re,
                friction_factor=f,
            ))

        for nm in node_names:
            result.nodes.append(NodePressureResult(
                node_name=nm,
                pressure=pressures.get(nm, 0.0),
                is_ambient=nodes[nm].ambient,
            ))

        return result

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _duct_flow(self, r: float, delta: float, fan: Any) -> Tuple[float, float]:
        """Flow Q through one duct and dQ/d(delta), from  R Q|Q| = delta + fan(Q)  (delta = P1 - P2). The left side minus the
        fan curve rises with Q, so the root is found by bracketing and bisection."""
        def fan_at(q: float) -> float:
            """Fan pressure; for a flow against the fan the curve is continued with its slope at zero (monotone)."""
            if fan is None:
                return 0.0
            if q >= 0.0:
                return self._fan_pressure(fan, q)
            f0 = self._fan_pressure(fan, 0.0)
            return f0 + q * (self._fan_pressure(fan, 1e-6) - f0) / 1e-6

        def g(q: float) -> float:
            return r * q * abs(q) - fan_at(q) - delta
        lo, hi = -1.0, 1.0
        for _ in range(60):
            if g(lo) <= 0.0:
                break
            lo *= 2.0
        for _ in range(60):
            if g(hi) >= 0.0:
                break
            hi *= 2.0
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if g(mid) < 0.0:
                lo = mid
            else:
                hi = mid
        q = 0.5 * (lo + hi)
        h = 1e-6 * max(1.0, abs(q))
        fan_slope = (fan_at(q + h) - fan_at(q)) / h
        return q, 1.0 / max(2.0 * r * abs(q) - fan_slope, 1e-6)

    @staticmethod
    def _components_without_fixed(n_nodes: int, links: list, fixed: set) -> List[int]:
        """First node of every connected part of the network that contains no fixed (ambient) node."""
        adj: List[List[int]] = [[] for _ in range(n_nodes)]
        for n1, n2 in links:
            if n1 is not None and n2 is not None:
                adj[n1].append(n2)
                adj[n2].append(n1)
        seen = set()
        firsts: List[int] = []
        for start in sorted(fixed) + list(range(n_nodes)):
            if start in seen:
                continue
            comp, stack = [], [start]
            seen.add(start)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nb in adj[cur]:
                    if nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
            if not any(c in fixed for c in comp):
                firsts.append(min(comp))
        return firsts

    def _compute_resistances(
        self, ducts: list
    ) -> Tuple[List[float], List[float]]:
        """Compute Darcy-Weisbach resistance R for each duct."""
        R_list: List[float] = []
        A_list: List[float] = []
        for duct in ducts:
            D = duct.diameter or 0.5
            L = duct.length if duct.length is not None else 1.0
            eps = duct.roughness or _SMOOTH
            A = math.pi * D**2 / 4.0

            # Estimate friction factor at turbulent Re≈1e5
            f = self._friction_factor(1e5, eps, D)

            # Darcy-Weisbach: ΔP = f L/D × ρ/2A² × Q²
            R = f * L / D * self._rho / (2.0 * A**2) if A > 0 else 1.0

            # Add minor losses (entry + exit)
            loss_in, loss_out = (duct.loss if duct.loss else (0.0, 0.0))
            R += (loss_in + loss_out) * self._rho / (2.0 * A**2) if A > 0 else 0.0

            R_list.append(max(R, 1e-6))  # minimum resistance prevents division-by-zero
            A_list.append(A)

        return R_list, A_list

    @staticmethod
    def _friction_factor(re: float, eps: float, D: float) -> float:
        """Swamee-Jain explicit approximation to Colebrook-White equation."""
        if re < 1.0:
            return 64.0  # effectively blocked
        if re < 2300.0:
            return 64.0 / re   # laminar
        relative_roughness = eps / D if D > 0 else 0.0
        # Swamee-Jain: valid for 5e-6 < ε/D < 0.05 and 5e3 < Re < 1e8
        arg = relative_roughness / 3.7 + 5.74 / (re ** 0.9)
        if arg <= 0:
            return 0.02
        return 0.25 / (math.log10(arg)) ** 2

    @staticmethod
    def _fan_pressure(fan: Any, Q: float) -> float:
        """
        Estimate fan pressure at flow rate *Q* from pump-curve data or
        max_pressure / max_flow linear interpolation.
        """
        if getattr(fan, "volume_flow", None) and getattr(fan, "pressure", None):
            vf = fan.volume_flow
            pr = fan.pressure
            if len(vf) >= 2 and len(vf) == len(pr):
                # Linear interpolation
                q = abs(Q)
                if q <= vf[0]:
                    return float(pr[0])
                if q >= vf[-1]:
                    return float(pr[-1])
                for i in range(len(vf) - 1):
                    if vf[i] <= q <= vf[i + 1]:
                        t = (q - vf[i]) / (vf[i + 1] - vf[i])
                        return float(pr[i] + t * (pr[i + 1] - pr[i]))
        max_q  = getattr(fan, "max_flow", None) or 1.0
        max_dp = getattr(fan, "max_pressure", None) or 100.0
        vfr    = getattr(fan, "volume_flow_rate", None)
        if vfr is not None:
            # Constant-flow fan: return max_dp regardless of Q
            return float(max_dp)
        # Simple linear fan curve: ΔP = max_dp × (1 - Q/max_q)
        q = abs(Q)
        return float(max_dp * max(0.0, 1.0 - q / max_q))

    def _compute_pressures(
        self,
        node_names: List[str],
        node_idx: Dict[str, int],
        ducts: list,
        Q: List[float],
        R: List[float],
        fan_dp: Dict[int, float],
        ambient_nodes: list,
    ) -> Dict[str, float]:
        """BFS from ambient nodes to assign gauge pressures."""
        pressures: Dict[str, float] = {}
        for n in ambient_nodes:
            pressures[n.name] = 0.0

        adj: Dict[str, List[Tuple[str, float]]] = {nm: [] for nm in node_names}
        for di, duct in enumerate(ducts):
            n1, n2 = duct.node_id_1, duct.node_id_2
            if n1 not in adj or n2 not in adj:
                continue
            q = Q[di]
            dp_duct = R[di] * q * abs(q)
            dp_fan  = fan_dp.get(di, 0.0)
            net = dp_duct - dp_fan
            adj[n1].append((n2, -net))   # pressure drops from n1→n2
            adj[n2].append((n1,  net))

        # BFS
        queue = list(pressures.keys())
        visited: Set[str] = set(pressures.keys())
        while queue:
            cur = queue.pop(0)
            for neighbour, dp in adj.get(cur, []):
                if neighbour not in visited:
                    pressures[neighbour] = pressures[cur] + dp
                    visited.add(neighbour)
                    queue.append(neighbour)

        # Any unreached nodes get NaN
        for nm in node_names:
            if nm not in pressures:
                pressures[nm] = float("nan")

        return pressures
