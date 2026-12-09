"""Frame times are saved in the .pyfcache file, so the next open does not read them from the data file again."""
import shutil
from pathlib import Path

import numpy as np
import pytest

from pyfds.results.viz.streams import SliceStream

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "results_room"


def test_times_are_saved_and_reused(tmp_path, monkeypatch):
    sf = next(FIX.glob("*.sf"), None)
    if sf is None:
        pytest.skip("no slice fixture")
    dst = tmp_path / sf.name
    shutil.copy(sf, dst)
    first = SliceStream(str(dst))
    t1 = np.array(first.times)
    assert (tmp_path / (sf.name + ".pyfcache")).exists() and len(t1) == first.n_frames

    def boom(self, idx):
        raise AssertionError("times were read from the data file again")

    monkeypatch.setattr(SliceStream, "first_floats", boom)
    again = SliceStream(str(dst))
    assert np.allclose(again.times, t1)
