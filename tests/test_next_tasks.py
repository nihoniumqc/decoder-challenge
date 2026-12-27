"""suite/next.json: the ranked tasks that wait for the next suite version (issues #215 and #218), and the 1x
budgets and first records of the v0.1 tasks, which stay ranked (issue #240)."""

import copy
import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "baselines"), str(ROOT / "evaluator")]
import categories  # noqa: E402

# Loaded by path: site/build.py is also imported as "build" by the site tests.
_spec = importlib.util.spec_from_file_location("suite_build", ROOT / "suite" / "build.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

NEXT = json.loads((ROOT / "suite" / "next.json").read_text())
SUITE = json.loads((ROOT / "suite" / "suite.json").read_text())
MANIFEST = ROOT / "suite" / "NEXT_MANIFEST.json"
PINNED = json.loads(MANIFEST.read_text())
RANKED = [t for t in NEXT["tasks"] if t["role"] == "scored"]
NAMES = {t["id"].rsplit("-", 2)[0] for t in RANKED}
COLOR = "color-memory.37-1-7"
KEPT = set(SUITE["shots_per_basis"])  # the v0.1 tasks


def switched():
    """(suite.json, board/leaders.json's entries) as the switch to v0.2 would leave them: next.json merged in."""
    suite = copy.deepcopy(SUITE)
    suite.update(version=NEXT["version"], tasks=SUITE["tasks"] + NEXT["tasks"],
                 out_of_suite_color_tasks=NEXT["out_of_suite_color_tasks"],
                 time_categories=copy.deepcopy(NEXT["time_categories"]))
    for k in ("shots_per_basis", "cap_seconds"):
        assert not set(NEXT[k]) & KEPT  # a v0.1 budget never changes
        suite[k].update(NEXT[k])
    leaders = json.loads((ROOT / "board" / "leaders.json").read_text())["leaders"]
    proposed = {f"{n}|initial": {"decoder": f"baselines:{b}"} for n, b in NEXT["baselines"].items()}
    assert not set(proposed) & set(leaders)
    return suite, {**leaders, **proposed}


def test_the_manifest_pins_exactly_the_tasks_from_the_suites_source():
    assert set(PINNED["tasks"]) == {t["id"] for t in NEXT["tasks"]}
    assert PINNED["source"] == SUITE["source"]
    assert MANIFEST.read_text() == build.one_line_per_task(PINNED)


def test_every_circuit_and_model_passes_emlint_with_the_tasks_own_redundancy():
    for t in NEXT["tasks"]:
        build.check_task(t)
        e = PINNED["tasks"][t["id"]]
        assert e["emlint"]["context"] == build.lint_settings(t)["context"]
        assert e["emlint"]["context"]["expected_redundancy"] == t["redundancy"]
        assert e["observables"] == int(t["code"].split("-")[1])
        outcomes = {**e["emlint"]["circuit"], **e["emlint"]["dem"], **e["emlint_provisional"]}
        assert set(outcomes.values()) == {"pass"}, t["id"]


def test_the_tasks_can_move_into_the_suite_as_they_are():
    """Both bases of each code, under ids that say the code, basis and rate, and nothing already used elsewhere."""
    for t in NEXT["tasks"]:
        assert t["id"] == f"{t['track']}.{t['code']}-{t['basis'].lower()}-p{t['p']}"
    assert [t["id"] for t in NEXT["tasks"] if t["role"] == "out_of_suite"] == NEXT["out_of_suite_color_tasks"]
    assert len(RANKED) == 2 * len(NAMES) == len(NEXT["tasks"]) - 2
    assert {(t["code"], t["basis"]) for t in RANKED} == {(n.split(".")[1], b) for n in NAMES for b in "XZ"}
    held_out = json.loads((ROOT / "suite" / "held_out.json").read_text())["codes"]
    reported = json.loads((ROOT / "suite" / "reported.json").read_text())["tasks"]
    assert not NAMES & {t["id"].rsplit("-", 2)[0] for t in SUITE["tasks"]}
    assert not NAMES & {f"{e['track']}.{e['code']}" for e in held_out}
    assert not NAMES & {e["name"] for e in reported}


def test_the_suite_in_force_is_still_the_frozen_one():
    assert SUITE["version"] == "0.1.0" and SUITE["frozen"] and NEXT["version"] != SUITE["version"]


def test_each_category_has_a_budget_cap_and_baseline_for_its_tasks():
    """The layout of suite.json from version 0.2 (issue #159): 10x at the top level, 1x under time_categories."""
    import baselines
    only = {"qldpc-memory.104-30-8", "qldpc-memory.90-4-9"}  # ranked at 1x only (#135, #215)
    for t in RANKED:
        assert t.get("time_categories") == (["1x"] if t["id"].rsplit("-", 2)[0] in only else None), t["id"]
    assert set(NEXT["time_categories"]) == {"1x"}
    ten, one = NEXT, NEXT["time_categories"]["1x"]
    assert set(ten["shots_per_basis"]) == set(ten["cap_seconds"]) == NAMES - only
    assert set(one["shots_per_basis"]) == set(one["cap_seconds"]) == NAMES | KEPT
    # Under 650 per basis, the calibration (300 at least) and the decode do not fit in one 1x job.
    assert min(one["shots_per_basis"].values()) >= 650
    assert set(NEXT["baselines"]) == (NAMES - only) | {f"{n}.1x" for n in NAMES | KEPT}
    assert all(isinstance(getattr(baselines, b), baselines.sinter.Decoder) for b in NEXT["baselines"].values())


def test_after_the_switch_every_ranked_name_has_what_an_official_run_asks_for():
    """evaluator/official.py's prepare refuses a run on a ranked name without a budget, a cap or a first record."""
    suite, leaders = switched()
    ranked = categories.ranked(suite)
    assert KEPT | {f"{n}.1x" for n in KEPT} <= set(ranked)  # the v0.1 tasks are ranked in both categories
    for name in ranked:
        assert None not in categories.budget(suite, name) and f"{name}|initial" in leaders, name
    assert {k.removesuffix("|initial") for k in leaders} == set(ranked)
    for name in KEPT:
        assert categories.budget(suite, name) == categories.budget(SUITE, name)
    assert set(categories.ranked(SUITE)) == KEPT  # and v0.1 itself still has one category


def test_the_color_code_is_alone_on_its_track_with_a_smaller_one_to_check_general_entries():
    """Issue #278. TRACKS.md copies the smaller code's figures."""
    color = [t for t in switched()[0]["tasks"] if t["track"] == "color-memory"]
    assert {t["code"] for t in color if t["role"] == "scored"} == {"37-1-7"} == {COLOR.split(".")[1]}
    small = {t["basis"]: t for t in color if t["role"] == "out_of_suite"}
    assert set(small) == {"X", "Z"} and {(t["code"], t["p"], t["source"]["rounds"]) for t in small.values()} == {("19-1-5", 0.003, 5)}
    x, z = (PINNED["tasks"][small[b]["id"]] for b in "XZ")
    row = next(r for r in (ROOT / "TRACKS.md").read_text().splitlines() if r.startswith("| Out-of-suite color code"))
    assert f"`{small['X']['id']}`, `{small['Z']['id']}`; {x['detectors']} detectors, {x['observables']} observable; " \
           f"{x['mechanisms']:,} / {z['mechanisms']:,} mechanisms in X / Z" in row


def test_the_1x_budgets_of_the_v01_tasks_follow_from_the_measured_times():
    """What serial BP+LSD-0 decodes in 6,000 s, both bases together, at the median official job's rate."""
    one, measured = NEXT["time_categories"]["1x"], NEXT["_serial_seconds_v01"]
    assert set(measured) == KEPT
    for name, seconds in measured.items():
        budget, fits = one["shots_per_basis"][name], 6_000 / (2 * seconds["median"])
        assert 0.99 * fits < budget <= fits, name
        assert 2 * budget * seconds["slowest"] < one["cap_seconds"][name]  # so 1.5 times it is under the ceiling


def test_next_builds_these_tasks_against_their_own_manifest(monkeypatch, capsys):
    seen = {}

    def fake(board, check_lint=True, tasks=None):
        seen["tasks"] = tasks
        return json.loads(json.dumps(PINNED))
    monkeypatch.setattr(build, "build", fake)
    assert build.main(["--board", "unused", "--next"]) == 0
    assert seen["tasks"] == NEXT["tasks"] and "NEXT_MANIFEST.json" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        build.main(["--board", "unused", "--next", "--reported", "all"])


def test_the_picks_are_the_decoders_the_tuning_ran(monkeypatch):
    """What reaches relay-bp is the same for each pick here and for its name in freeze/scout_ranked.json."""
    import baselines
    import numpy as np
    import relay_bp
    sys.path.insert(0, str(ROOT / "freeze"))
    import sweep
    settings = json.loads((ROOT / "freeze" / "scout_ranked.json").read_text())["decoders"]
    seen = []
    monkeypatch.setattr(relay_bp, "RelayDecoderF64", lambda H, p, **kw: seen.append(kw))

    def reaches(decoder):
        decoder.make(np.eye(2, dtype=np.uint8), np.full(2, 0.01))
        return seen.pop()

    # The color code (#181) and the v0.1 tasks (#240) were not in that run.
    picks = {n: b for n, b in NEXT["baselines"].items()
             if categories.task_of(n) in NAMES - {COLOR}}
    assert set(categories.tasks_of(picks)) == NAMES - {COLOR}
    for name in set(picks.values()) - {"relaybp"}:
        ran = settings[name]
        if isinstance(ran, str):
            assert ran == name  # the tuning took it from baselines.py by this name
            continue
        kw = {k: v for k, v in ran.items() if k != "interval"}
        want = sweep.make_decoder(name, dict(
            baselines.RELAY, **kw, gamma_dist_interval=baselines.RELAY_INTERVALS[ran["interval"]]))
        assert reaches(getattr(baselines, name)) == reaches(want), name
