"""summarize_pvt_batch.py medians, counts and the strata kept apart, on a tiny synthetic CSV."""
# ruff: noqa: E501
import importlib.util
from pathlib import Path

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "summarize_pvt_batch.py"
_spec = importlib.util.spec_from_file_location("summarize_pvt_batch", _P)
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)


def _row(stratum, res, w3, nat="", status="ok", valid=None, reason=""):
    r = {k: "" for k, _, _ in sb.METRICS}
    r.update({"stratum": stratum, "protoss_result": res, "status": status, "observed_race": "Protoss",
              "result": {"Win": "Victory", "Loss": "Defeat"}.get(res if valid is None else valid, ""),
              "result_reason": reason,
              "workers_3min": w3, "natural_start_t": nat})
    return r


def test_stat_median_iqr_and_counts():
    assert sb.stat([20.0, 30.0, 40.0], 4, "n") == "30 (25 to 35) 3 of 4"
    assert sb.stat([], 4, "t") == "none (0 of 4)"
    assert sb.stat([100.0], 1, "t") == "1:40 (1:40 to 1:40) 1 of 1"


def test_summary_keeps_strata_apart_and_counts_missing():
    rows = [_row("A", "Win", "20", "100"), _row("A", "Loss", "30", ""), _row("A", "Win", "", "", "failed"),
            _row("B", "Win", "50", "200")]
    text = sb.summary(rows)
    a, b = text.split("## Stratum B")
    assert "3 sampled, 2 played, 1 failed" in a
    assert "| Workers at 3:00 | 25 (22.5 to 27.5) 2 of 2 |" in a
    assert "| Natural townhall start | 1:40 (1:40 to 1:40) 1 of 2 |" in a
    assert "50 (50 to 50) 1 of 1" in b.split("## v5")[0]
    assert "not a bot evaluation" in text and "banks nothing" in text


def test_unverified_row_is_excluded_and_counted_despite_its_kept_values():
    rows = [_row("A", "Win", "20"), _row("A", "Win", "99", status="unverified")]
    a = sb.summary(rows).split("## Stratum A")[1].split("## v5")[0]
    assert "2 sampled, 1 played, 1 failed (1 of them unverified" in a
    assert "1 wins, 0 losses" in a
    assert "| Workers at 3:00 | 20 (20 to 20) 1 of 1 |" in a and "99" not in a


def test_wins_losses_use_validated_result_and_count_the_rest():
    rows = [_row("A", "Win", "20"), _row("A", "Loss", "30"),
            _row("A", "Win", "40", valid="", reason="partial capture"),  # index says Win, no valid result
            _row("A", "Loss", "50", valid="Win")]  # index says Loss, observation says Victory
    a = sb.summary(rows).split("## Stratum A")[1].split("## v5")[0]
    assert "2 wins, 1 losses, 1 without a valid result (1 partial capture)" in a
    assert "| Workers at 3:00 | 35 (27.5 to 42.5) 4 of 4 | 35 (27.5 to 42.5) 2 of 2 | 30 (30 to 30) 1 of 1 | 40 (40 to 40) 1 of 1 |" in a


def test_ok_row_observing_another_race_is_excluded_and_counted():
    bad = _row("A", "Win", "99")
    bad["observed_race"] = "Terran"
    text = sb.summary([_row("A", "Win", "20"), bad])
    assert "Observed player not Protoss: 1" in text
    assert "| Workers at 3:00 | 20 (20 to 20) 1 of 1 |" in text.split("## v5")[0]
