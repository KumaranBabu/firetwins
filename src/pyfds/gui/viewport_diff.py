"""Incremental scene update: keep the actors whose drawing is unchanged, add and remove only the rest (review M11).

Qt-free and plotter-agnostic, so it is unit tested with a fake plotter (the real viewport cannot be built headless).
Every item is described by a hashable *signature* of everything that affects how it is drawn; an actor is reused
when an item with the same signature was drawn last time. A *frame* signature covers what cannot be patched
(the lights, the ground plane size, the render mode): when it changes the whole scene is rebuilt as before.
"""
from __future__ import annotations

import hashlib
from typing import Any, Callable, Dict, Hashable, List, Sequence, Tuple

Item = Tuple[Hashable, Callable[[], Any]]          # (signature, builder returning the new actor)


def mesh_digest(mesh: Any) -> str:
    """A short digest of a dataset's geometry (points and, for polygon data, faces)."""
    h = hashlib.blake2b(digest_size=12)
    try:
        h.update(mesh.points.tobytes())
        h.update(str((mesh.n_points, mesh.n_cells)).encode())
        faces = getattr(mesh, "faces", None)
        if faces is not None:
            h.update(faces.tobytes())
    except Exception:                               # an unusual dataset: make the signature unique, so it is redrawn
        h.update(str(id(mesh)).encode())
    return h.hexdigest()


class SceneDiff:
    def __init__(self, plotter: Any) -> None:
        self.plotter = plotter
        self._frame: Hashable = None
        self._actors: Dict[Hashable, List[Any]] = {}
        self.reused = 0                             # actors kept over the last sync (for tests and diagnostics)

    def forget(self) -> None:
        """Drop all knowledge (the plotter was cleared elsewhere)."""
        self._frame = None
        self._actors = {}

    def sync(self, frame: Hashable, items: Sequence[Item]) -> Tuple[bool, List[Any]]:
        """Bring the plotter in line with *items*. Returns ``(rebuilt, actors)`` with one actor per item, in order."""
        rebuilt = frame != self._frame
        if rebuilt:
            self.plotter.clear()
            self._actors = {}
            self._frame = frame
        old, new, out = self._actors, {}, []
        self.reused = 0
        for sig, build in items:
            bucket = old.get(sig)
            if bucket:
                actor = bucket.pop()
                self.reused += 1
            else:
                actor = build()
            new.setdefault(sig, []).append(actor)
            out.append(actor)
        for bucket in old.values():
            for actor in bucket:
                self.plotter.remove_actor(actor, render=False)
        self._actors = new
        return rebuilt, out
