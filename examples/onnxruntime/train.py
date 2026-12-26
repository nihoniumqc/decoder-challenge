"""Train the example's two small networks and write weights.npz beside decoder.py. It takes a few seconds.

    uv run python examples/onnxruntime/train.py

The circuits are distance-3 surface code memories from Stim, which are in no task. Training is plain NumPy here.
For a real entry, use any framework on your own machine: you submit only the weights and the Python that builds the
network.
"""

import argparse
import pathlib

import numpy as np
import stim

from decoder import WEIGHTS, model_key

HIDDEN, STEPS, BATCH, RATE = 32, 3000, 512, 0.01
SCALE_0, SCALE_1 = 64, 32  # the weights are rounded to 1/64 in the first layer and 1/32 in the second


def circuit(basis):
    return stim.Circuit.generated(f"surface_code:rotated_memory_{basis}", distance=3, rounds=3,
                                  after_clifford_depolarization=0.01, before_measure_flip_probability=0.01,
                                  after_reset_flip_probability=0.01, before_round_data_depolarization=0.01)


def train(circ, seed):
    """{layer: integer array} of a network with one hidden layer, trained with Adam on the logistic loss."""
    rng = np.random.default_rng(seed)
    dets, obs = circ.compile_detector_sampler(seed=seed).sample(STEPS * BATCH, separate_observables=True)
    n, k = dets.shape[1], obs.shape[1]
    w = [rng.normal(0, n**-0.5, (n, HIDDEN)), np.zeros(HIDDEN), rng.normal(0, HIDDEN**-0.5, (HIDDEN, k)), np.zeros(k)]
    mean, var = [np.zeros_like(a) for a in w], [np.zeros_like(a) for a in w]
    for step in range(STEPS):
        x, y = (a[step * BATCH:(step + 1) * BATCH].astype(float) for a in (dets, obs))
        h = np.maximum(x @ w[0] + w[1], 0)
        error = (1 / (1 + np.exp(-(h @ w[2] + w[3]))) - y) / BATCH
        back = (error @ w[2].T) * (h > 0)
        for i, g in enumerate((x.T @ back, back.sum(axis=0), h.T @ error, error.sum(axis=0))):
            mean[i] = 0.9 * mean[i] + 0.1 * g
            var[i] = 0.999 * var[i] + 0.001 * g * g
            w[i] -= (RATE * (1 - step / STEPS) * (mean[i] / (1 - 0.9 ** (step + 1)))
                     / (np.sqrt(var[i] / (1 - 0.999 ** (step + 1))) + 1e-8))
    scales = (SCALE_0, SCALE_0, SCALE_1, SCALE_0 * SCALE_1)
    return {name: np.round(a * s).astype(np.int32) for name, a, s in zip(("w0", "b0", "w1", "b1"), w, scales)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=pathlib.Path, default=WEIGHTS)
    out, arrays = ap.parse_args().out, {}
    for seed, basis in enumerate("xz"):
        circ = circuit(basis)
        key = model_key(circ.detector_error_model(decompose_errors=True))
        arrays |= {f"{key}.{name}": a for name, a in train(circ, seed).items()}
    np.savez_compressed(out, **arrays)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
