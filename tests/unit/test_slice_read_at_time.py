"""Review L14: read_at_time returns the closest frame without holding every frame of the file."""
from __future__ import annotations

import struct

import numpy as np

from pyfds.results.reader_slice import SliceReader


def _rec(b: bytes) -> bytes:
    return struct.pack("<i", len(b)) + b + struct.pack("<i", len(b))


def _write(path, times):
    with open(path, "wb") as fh:
        for text in ("TEMPERATURE", "temp", "C"):
            fh.write(_rec(text.ljust(30).encode()))
        fh.write(_rec(struct.pack("<6i", 1, 2, 1, 2, 1, 1)))
        for t in times:
            fh.write(_rec(struct.pack("<f", t)))
            fh.write(_rec(np.full(4, t, dtype="<f4").tobytes()))


def test_closest_frame_is_returned_and_far_target_gives_none(tmp_path):
    f = tmp_path / "s.sf"
    _write(f, [0.0, 1.0, 2.0, 3.0, 4.0])
    _h, frame = SliceReader().read_at_time(str(f), 2.2, tolerance=0.5)
    assert frame is not None and frame.time == 2.0 and float(frame.data.flat[0]) == 2.0
    _h, none = SliceReader().read_at_time(str(f), 9.0, tolerance=0.5)
    assert none is None
    _h, first = SliceReader().read_at_time(str(f), 0.1, tolerance=0.5)
    assert first.time == 0.0
