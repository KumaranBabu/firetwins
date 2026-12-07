"""Drawing one scene item (an ``ActorSpec``) into the plotter; mixed into ``Viewport3D``."""
from __future__ import annotations


class ViewportActorsMixin:
    def _add_spec(self, spec, key, selected, pickable, highlight):
        color = highlight if selected else spec.color
        extra = {"pbr": True, "metallic": spec.pbr[0], "roughness": spec.pbr[1]} if spec.pbr else {}
        if spec.texture:
            extra["texture"] = self._texture(spec.texture)
            color = highlight if selected else "white"       # the image supplies the colour (a selection still tints it)
        actor = self.plotter.add_mesh(
            spec.mesh, color=color, style=spec.style, opacity=spec.opacity, label=spec.label,
            show_edges=spec.edges, edge_color="#101010",
            smooth_shading=spec.smooth, split_sharp_edges=spec.smooth, pickable=pickable, **extra,
        )
        if spec.texture and spec.pbr:
            tex = extra["texture"]          # physically based shading takes its colour image from the property
            tex.SetUseSRGBColorSpace(True)
            actor.GetProperty().SetBaseColorTexture(tex)
        return actor

    def _texture(self, data: str):
        """The ``pv.Texture`` for base64 image data, decoded once and kept (a refresh redraws every actor)."""
        cache = self.__dict__.setdefault("_textures", {})
        if data not in cache:
            import base64
            import io
            import numpy as np
            import pyvista as pv
            from PIL import Image
            img = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
            cache.pop(next(iter(cache))) if len(cache) >= 16 else None      # bounded: the oldest decoded texture goes first
            cache[data] = pv.Texture(np.asarray(img))
        return cache[data]
