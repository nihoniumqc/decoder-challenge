"""The onnxruntime example (examples/onnxruntime/): it trains, decodes, and keeps to the rules it is there to show."""

import importlib
import os
import pathlib
import sys

import numpy as np
import pytest
import stim

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "onnxruntime"
MODULES = ("decoder", "onnx_graph", "train")
sys.path.insert(0, str(ROOT / "verify"))
import weights_format  # noqa: E402


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    """(train, decoder) as modules, with freshly trained weights in a temporary directory."""
    # Their names are common ones, so they leave sys.modules again.
    kept = {n: sys.modules.pop(n) for n in MODULES if n in sys.modules}
    sys.path.insert(0, str(EXAMPLE))
    try:
        train, decoder = importlib.import_module("train"), importlib.import_module("decoder")
    finally:
        sys.path.remove(str(EXAMPLE))
        for n in MODULES:
            sys.modules.pop(n, None)
        sys.modules.update(kept)
    decoder.WEIGHTS = tmp_path_factory.mktemp("weights") / "weights.npz"
    train.STEPS = 600
    with pytest.MonkeyPatch.context() as m:
        m.setattr(sys, "argv", ["train.py", "--out", str(decoder.WEIGHTS)])
        train.main()
    return train, decoder


def compiled(example, basis, shots=4000):
    train, decoder = example
    circ = train.circuit(basis)
    dets, obs = circ.compile_detector_sampler(seed=7).sample(shots, separate_observables=True, bit_packed=True)
    d = decoder.decoder.compile_decoder_for_dem(dem=circ.detector_error_model(decompose_errors=True))
    return (lambda a: d.decode_shots_bit_packed(bit_packed_detection_event_data=a)), dets, obs


@pytest.mark.parametrize("basis", ["x", "z"])
def test_it_decodes_each_shot_on_its_own(example, basis):
    decode, dets, obs = compiled(example, basis)
    pred = decode(dets)
    assert pred.dtype == np.uint8 and pred.shape == obs.shape
    assert (pred != obs).mean() < 0.75 * (obs != 0).mean()  # the all-zeros decoder's failures
    order = np.random.default_rng(1).permutation(len(dets))
    assert (decode(dets[order]) == pred[order]).all()
    for size in (1, 7, 350):
        assert (np.vstack([decode(dets[i:i + size]) for i in range(0, 700, size)]) == pred[:700]).all()
    assert decode(dets[:0]).shape == (0, 1)


@pytest.mark.skipif(not os.path.isdir("/proc/self/task"), reason="counts threads in /proc")
def test_onnxruntime_starts_no_thread(example):
    decode, dets, _ = compiled(example, "x")
    before = len(os.listdir("/proc/self/task"))
    decode, _, _ = compiled(example, "x")
    decode(dets)
    assert len(os.listdir("/proc/self/task")) == before


def test_the_weights_are_a_submittable_file_of_integers(example):
    _, decoder = example
    assert weights_format.problem("weights.npz", decoder.WEIGHTS.read_bytes()) is None
    with np.load(decoder.WEIGHTS, allow_pickle=False) as f:
        assert len(f.files) == 8 and all(f[n].dtype == np.int32 for n in f.files)


def test_it_refuses_what_it_cannot_decode_exactly(example):
    _, decoder = example
    with pytest.raises(ValueError, match="no network for this"):
        decoder.decoder.compile_decoder_for_dem(dem=stim.DetectorErrorModel("error(0.1) D0 L0"))
    w = {"w0": np.ones((3, 2)), "b0": np.zeros(2), "w1": np.ones((2, 1)), "b1": np.zeros(1)}
    decoder.session(w)
    for bad in ({"w0": np.full((3, 2), 0.5)}, {"w1": np.full((2, 1), 2.0**22)}):
        with pytest.raises(ValueError, match="exact"):
            decoder.session(w | bad)
