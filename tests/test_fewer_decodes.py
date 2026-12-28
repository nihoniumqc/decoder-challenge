"""What an official run no longer decodes from suite version 0.2 (RULES.md, "What v0.2 does not decode"): the reigning
record on a task the entry does not claim, and 12 of the 16 shards of a baseline without the record."""

import json
import shutil

import pytest

from test_archive_rescore import N, TASK, archive, one_observable, rescore, run_dir  # noqa: F401
from test_categories import FAST, LIVE, T, TASKS, on_suite, suite
from test_official import board, candidate, edit, official, prepare  # noqa: F401
from test_own_record import adjudicate, edit_result, matrix, only_claimant
from test_shared_run import BPLSD, QLDPC, RELAY, decode_jobs, draw, page, plan_shared, publish, world  # noqa: F401
from test_site import add_entry, build, pooled, task_result, tree
import categories
import evaluate
import site_pages

HOLDER = "baseline-bplsd0"  # holds every 1x record in on_suite


def enter(c, sid, names):
    """Give the candidate these tasks, in the suite version it declares."""
    version = json.loads((c / "submissions" / sid / "submission.json").read_text())["challenge_version"]
    edit(c, sid=sid, task_ids=[f"{n}@{version}" for n in names])


def plan_of(tmp, version, baseline, claims=(), sid="my-decoder", names=(T, FAST)):
    on_suite(dict(suite(), version=version))
    c = candidate(tmp, [], sid=sid)
    names = [n for n in names if version >= "0.2" or n != FAST]
    enter(c, sid, names)
    edit(c, sid=sid, **({"claims": list(claims)} if claims else {}), **({"baseline": True} if baseline else {}))
    return prepare(c, tmp, sid=sid)


# ---------------------------------------------------------------- the plan


@pytest.mark.parametrize("baseline, claims, sid, shards", [
    (True, (), "my-decoder", {T: 4, FAST: 4}),          # a baseline without the record
    (True, (), HOLDER, {T: 4, FAST: 16}),               # the holder of the 1x record
    (True, (), "baseline-relaybp", {T: 16, FAST: 4}),   # the holder of the 10x record
    (True, (FAST,), "my-decoder", {T: 4, FAST: 16}),    # a claim always gets every shard
    (True, (T,), "my-decoder", {T: 16, FAST: 4}),
    (False, (), "my-decoder", {T: 1, FAST: 1}),
    (False, (FAST,), "my-decoder", {T: 1, FAST: 16})])
def test_the_shards_of_each_kind_of_entry(tmp_path, board, capsys, baseline, claims, sid, shards):  # noqa: F811
    assert plan_of(tmp_path, "0.2.0", baseline, claims, sid)["shards"] == shards
    # The reigning record is decoded on the claimed tasks' shards alone.
    assert matrix(tmp_path, capsys) == [(t, k) for t in claims for k in range(16)]


@pytest.mark.parametrize("version", ["0.1.0", "0.1.9"])
@pytest.mark.parametrize("baseline, claims, shards", [(True, (), 16), (False, (), 1), (False, (T,), 16)])
def test_before_0_2_nothing_changes(tmp_path, board, capsys, version, baseline, claims, shards):  # noqa: F811
    assert plan_of(tmp_path, version, baseline, claims)["shards"] == {T: shards}
    assert matrix(tmp_path, capsys) == [(T, k) for k in range(shards)]


def test_a_new_holder_of_a_1x_record_leaves_the_old_one_with_four_shards(tmp_path, board):  # noqa: F811
    plan_of(tmp_path, "0.2.0", True, sid=HOLDER)
    doc = json.loads((board / "leaders.json").read_text())
    doc["leaders"][f"{FAST}|general"] = {"id": "x", "submission": "submissions/x", "decoder": "m:d"}
    (board / "leaders.json").write_text(json.dumps(doc))
    assert prepare(tmp_path / "candidate", tmp_path, sid=HOLDER)["shards"] == {T: 4, FAST: 4}


def test_a_suite_with_few_shards_never_gives_a_baseline_more():
    s = suite()
    assert categories.baseline_shards(dict(s, shards=3), FAST) == 3
    assert categories.baseline_shards(dict(s, shards=3), T) == 3
    assert categories.baseline_shards(s, FAST) == 4 and categories.baseline_shards(s, T) == 4
    # Before 0.2, every baseline gets all shards on the task page as well as in the plan.
    assert categories.baseline_shards(LIVE, T) == 16


# ---------------------------------------------------------------- the envelope


@pytest.fixture
def alone(tmp_path, monkeypatch):
    """Four shards of seed A decoded by the entry alone, under suite version 0.2."""
    monkeypatch.setattr(evaluate, "suite", lambda: suite())
    for k in range(4):
        run_dir(tmp_path / "one", "A", k + 1)
        d = tmp_path / "results" / evaluate.unit_name(TASK, "A", k)
        d.parent.mkdir(exist_ok=True)
        shutil.move(tmp_path / "one" / f"{TASK}.A", d)
        for f in d.glob("arrays/*.fail-leader.npy"):
            f.unlink()
        edit_result(d, lambda r, k=k: (only_claimant(r), r.update(shard=k, leader="record")))
    return tmp_path / "results"


def test_an_unclaimed_task_is_judged_without_the_record_and_rescores(tmp_path, alone, capsys):
    env = adjudicate(tmp_path, alone, shards={TASK: 4})
    e = env["tasks"][TASK]
    assert e["leader"] is None and e["leader_not_decoded"] == "record"
    assert e["claimant"]["pooled"]["shots"] == 4 * 2 * N and len(e["claimant"]["shards"]) == 4
    assert env["valid_tasks"] == {TASK: True} and e["evidence_level"] == "statistically_validated"
    assert not env["verdicts"][TASK]["significant_record"] and env["protocol_reruns"] == []
    capsys.readouterr()
    archive(alone, tmp_path / "a.tar.gz", capsys)
    code, report = rescore(alone, tmp_path, capsys, archive_path=tmp_path / "a.tar.gz")
    assert code == 0 and report["problems"] == [] and report["envelope_sha256_matches"]


def test_a_claimed_task_without_the_records_decode_is_never_read_as_a_loss(tmp_path, alone):
    with pytest.raises(SystemExit, match="the reigning record's decode is missing"):
        adjudicate(tmp_path, alone, shards={TASK: 4}, claims=[TASK])


def test_a_v0_1_envelope_has_no_new_field(tmp_path, alone, monkeypatch):
    monkeypatch.setattr(evaluate, "suite", lambda: suite("0.1.0"))
    assert "leader_not_decoded" not in adjudicate(tmp_path, alone, shards={TASK: 4})["tasks"][TASK]


# ---------------------------------------------------------------- the board


def entry_page(tmp, sid, results, claimed=False, version="0.2.0", others=()):
    root = tree(tmp)
    s = json.loads((root / "suite" / "suite.json").read_text())
    (root / "suite" / "suite.json").write_text(json.dumps(dict(s, version=version)))
    row = {"stage_a": {t: {"claimed": claimed} for t in results}, "label": "official"}
    add_entry(root, sid, results, extra_env=row)
    for name, label in others:
        add_entry(root, name, {T: task_result(T, pooled(44))}, extra_env={"label": label})
    build.build(tmp / "out", root=root)
    return (tmp / "out" / "entries" / f"{sid}.html").read_text(), (tmp / "out" / "tasks" / f"{T}.html").read_text()


def apart(rid):
    r = task_result(T, pooled(30))
    r.update(leader=None, leader_not_decoded=rid)
    return {T: r}


def test_the_pages_say_that_the_two_rates_come_from_different_shots(tmp_path):
    entry, task = entry_page(tmp_path, "e", apart("record"), others=[("record", "official")])
    row = entry.split("<dt>Reigning record, other shots</dt>")[1].split("</dd>")[0]
    assert "2.20% (44 / 2,000)" in row and "href='../entries/record.html'" in row
    assert "come from different shots" in row and "same shots</dt>" not in entry
    assert "not decoded on such an entry's shots" in task


@pytest.mark.parametrize("others", [[], [("record", "draft")]])
def test_without_an_official_result_of_the_record_the_page_shows_no_rate(tmp_path, others):
    row = entry_page(tmp_path, "e", apart("record"), others=others)[0].split("other shots</dt>")[1].split("</dd>")[0]
    assert "<code>record</code>, which has no other official result" in row and "%" not in row


def test_an_entry_that_is_the_record_is_not_shown_against_itself(tmp_path):
    row = entry_page(tmp_path, "e", apart("e"))[0].split("other shots</dt>")[1].split("</dd>")[0]
    assert "no other official result" in row and "%" not in row


def test_a_result_that_holds_the_records_decode_reads_as_before(tmp_path):
    entry, task = entry_page(tmp_path, "e", {T: task_result(T, pooled(30))}, version="0.1.0")
    assert "<dt>Reigning record, same shots</dt><dd>2.00% (40 / 2,000)</dd>" in entry
    assert "other shots" not in entry and "no record claimed" in task and "different shots" not in task


# ---------------------------------------------------------------- a whole shared run in the 1x category


@pytest.mark.parametrize("lost", [False, True])
def test_a_shared_run_at_1x_compares_the_shards_both_baselines_decoded(world, capsys, monkeypatch, lost):  # noqa: F811
    tmp, name = world, f"{QLDPC[0]}.1x"
    s = evaluate.suite()
    for t in s["tasks"]:
        t["time_categories"] = ["10x", "1x"]
    s.update(shards=6, time_categories={"1x": {"shots_per_basis": dict.fromkeys(TASKS, 300),
                                               "cap_seconds": dict.fromkeys(TASKS, 9000)}})
    official.SUITE.write_text(json.dumps(s))
    doc = json.loads((tmp / "board" / "leaders.json").read_text())
    for t in TASKS:
        doc["leaders"][f"{t}.1x|initial"] = {"id": RELAY, "submission": "baselines", "decoder": "baselines:relaybp"}
    (tmp / "board" / "leaders.json").write_text(json.dumps(doc))
    monkeypatch.setattr(evaluate, "leader_for", lambda task, regime: doc["leaders"][f"{task}|initial"])
    monkeypatch.setattr(evaluate, "calibrate_cap", lambda *a: (1000.0, {"wall_seconds": 1.0, "predicted_serial_seconds": 10.0}))

    plan_shared(tmp, capsys, [BPLSD, RELAY])  # extracts both
    for sid in (BPLSD, RELAY):
        enter(tmp / "candidate", sid, [name])
    sha = "ab" * 20
    capsys.readouterr()
    official.main(["shared", "--candidates", str(tmp / "candidate"), "--entries", f"1:{sha}:{BPLSD} 2:{sha}:{RELAY}"])
    shared = json.loads(capsys.readouterr().out)
    draw(tmp, shared["tasks"])
    recs = []
    for entry in shared["include"]:
        decode_jobs(tmp, capsys, entry)
        recs.append(publish(tmp, capsys, entry["submission_id"]))
    few, holder = (r["envelope"]["tasks"][name] for r in recs)
    assert [len(x["claimant"]["shards"]) for x in (few, holder)] == [4, 6]
    assert few["leader"] is None and holder["leader"]["same_decode_as"] == "claimant"
    assert few["claimant"]["pooled"]["shots"] == 4 * 600
    if lost:  # another draw replaced the record's result: nothing is shown as the same shots
        p = tmp / "board" / "results" / f"{RELAY}.json"
        rec = json.loads(p.read_text())
        rec["envelope"]["tasks"][name]["stage_a"]["shards"][1]["arrays"] = {"other": {}}
        p.write_text(json.dumps(rec))
        assert "is not on the board" in page(tmp, BPLSD)[0]
        return
    f = sum(d["pooled"]["failures"] for d in holder["claimant"]["shards"][:4])
    assert f"({f:,} / 2,400)" in page(tmp, BPLSD)[0] and f < holder["claimant"]["pooled"]["failures"]


def test_the_task_page_gives_a_baselines_shards(tmp_path, monkeypatch):
    monkeypatch.setattr(site_pages, "detection_rows", lambda *a: [])
    v02 = {"suite": suite(), "status": "frozen"}
    rows = ["".join(site_pages.draft_figures(v02, n)) for n in (T, FAST)]
    assert all("; 4 for a baseline that does not hold the record" in r for r in rows)
    v01 = {"suite": LIVE, "status": "frozen"}
    assert "4 for a baseline" not in "".join(site_pages.draft_figures(v01, T))
