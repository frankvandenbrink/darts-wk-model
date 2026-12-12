import json

import numpy as np
import pytest

from dartswk import cli
from dartswk import correctscore as cs
from dartswk import honderdtachtig as h
from dartswk.setmodel import hold_kansen, setstand_verdeling


@pytest.mark.parametrize("n", [3, 4, 7])
@pytest.mark.parametrize("p, sigma", [(0.5, 0.0), (0.7, 0.3), (0.9, 0.3)])
def test_legverdeling_somt_tot_1(n, p, sigma):
    pl = h.legverdeling(p, n, sigma=sigma)
    assert len(pl) == h.max_legs(n) + 1
    assert pl.sum() == pytest.approx(1.0, abs=1e-12)
    assert (pl >= 0).all()
    assert pl[:3 * n].sum() == pytest.approx(0.0, abs=1e-15)   # minstens n sets van 3 legs
    assert pl[3 * n] > 0 and pl[-1] > 0                          # whitewash en sudden death in de laatste set


def test_leg_dp_setstanden_gelijk_aan_exacte_dp():
    ha, hb = hold_kansen(0.3, 0.6)
    legs, standen = h._legs_dp(np.array([ha]), np.array([hb]), 4)
    exact = setstand_verdeling(ha, hb, 4)
    for st, q in exact.items():
        assert standen[st][0] == pytest.approx(q, abs=1e-12)
    assert legs.sum() == pytest.approx(1.0, abs=1e-12)


def test_setstanden_gelijk_aan_cs_odds():
    """Zelfde koppeling als cs-odds (marge, hold, σ): de setstanden uit de leg-DP vallen samen met correctscore."""
    p, n, sigma, hold = 0.68, 3, 0.3, 0.6
    d0 = cs._d0(p, n, hold, sigma)
    ha, hb = cs._holds(np.clip(d0 + sigma * cs._GH_X, cs.D_MIN, cs.D_MAX), hold)
    _, standen = h._legs_dp(ha, hb, n)
    v = cs.verdeling(p, n, hold, sigma)
    for st in cs.standen(n):
        assert float(standen[st] @ cs._GH_W) == pytest.approx(v[st], abs=2e-4)


def test_kansen_tellen_op_tot_1():
    r = h.bereken(0.7, 3, 0.3, 0.2)
    for rij in r["totaal_over_under"] + r["speler1_over_under"] + r["speler2_over_under"]:
        assert rij["over"] + rij["under"] == pytest.approx(1.0, abs=1e-5)
        assert rij["odd_over"] == pytest.approx(1 / rij["over"], abs=0.01)
    assert sum(x["kans"] for x in r["meeste_180s"].values()) == pytest.approx(1.0, abs=1e-5)
    assert sum(r["legverdeling"].values()) == pytest.approx(1.0, abs=1e-4)


def test_symmetrie_gelijke_spelers_en_rates():
    m = h.bereken(0.5, 4, 0.25, 0.25)["meeste_180s"]
    assert m["speler1"]["kans"] == pytest.approx(m["speler2"]["kans"], abs=1e-9)
    assert m["speler1"]["odd"] == m["speler2"]["odd"]
    r = h.bereken(0.5, 4, 0.25, 0.25)
    assert r["speler1_over_under"] == r["speler2_over_under"]


def test_hogere_rate_meer_kans_op_meeste_180s():
    vorige = 0.0
    for rate1 in (0.15, 0.2, 0.25, 0.3, 0.4):
        q = h.bereken(0.5, 3, rate1, 0.2)["meeste_180s"]["speler1"]["kans"]
        assert q > vorige
        vorige = q
    m = h.bereken(0.5, 3, 0.3, 0.2)["meeste_180s"]
    assert m["speler1"]["kans"] > m["speler2"]["kans"]


@pytest.mark.parametrize("p, n, r1, r2", [(0.7, 3, 0.3, 0.2), (0.55, 5, 0.35, 0.28), (0.9, 7, 0.1, 0.0)])
def test_verwachting_totaal_is_el_maal_som_rates(p, n, r1, r2):
    r = h.bereken(p, n, r1, r2)
    pl = h.legverdeling(p, n)
    el = float((np.arange(len(pl)) * pl).sum())
    v = r["verwacht"]
    assert v["legs"] == pytest.approx(el, abs=1e-4)
    assert v["totaal"] == pytest.approx(el * (r1 + r2), abs=1e-4)
    assert v["speler1"] == pytest.approx(el * r1, abs=1e-4)
    assert v["speler2"] == pytest.approx(el * r2, abs=1e-4)
    # ook uit de mengselverdeling zelf: E[X1 + X2] = Σ_k P(X1 + X2 > k)
    lijnen = [k + 0.5 for k in range(120)]
    over = sum(x["over"] for x in h.bereken(p, n, r1, r2, lijnen=lijnen)["totaal_over_under"])
    assert over == pytest.approx(el * (r1 + r2), abs=1e-3)


def test_dagvorm_meer_spreiding_in_legs():
    pl0, pl3 = h.legverdeling(0.6, 3, sigma=0.0), h.legverdeling(0.6, 3, sigma=0.3)
    L = np.arange(len(pl0))
    assert (L * pl3).sum() < (L * pl0).sum()   # dagvorm: vaker een whitewash, dus minder legs


def test_lijnen():
    assert h.halve_lijnen(8.25, 3) == [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5]
    assert h.halve_lijnen(2.0, 3) == [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]
    r = h.bereken(0.6, 3, 0.3, 0.2, lijnen=[6.5, 7.5])
    assert [x["lijn"] for x in r["totaal_over_under"]] == [6.5, 7.5]
    with pytest.raises(ValueError):
        h.bereken(0.6, 3, 0.3, 0.2, lijnen=[7])
    with pytest.raises(ValueError):
        h.bereken(0.6, 3, -0.1, 0.2)


def test_cli_tabel(capsys):
    cli.main(["180-odds", "1.40", "3.00", "--sets", "3", "--rate1", "0.30", "--rate2", "0.20",
              "--speler1", "Littler", "--speler2", "Humphries"])
    uit = capsys.readouterr().out
    assert "180-model: Littler – Humphries, first to 3 sets" in uit
    assert "Verwacht aantal legs:" in uit and "Totaal 180s, over/under" in uit
    assert "Meeste 180s (3-weg)" in uit and "180s Littler, over/under" in uit and "180s Humphries" in uit
    assert "gelijk" in uit and "0,682" in uit and "dagvorm σ 0,3" in uit
    assert "%" in uit and "18+" in uit
    regel = next(r for r in uit.splitlines() if r.strip().startswith("Littler") and "%" in r)
    assert "," in regel and "." not in regel   # komma als decimaalteken


def test_cli_json(capsys):
    cli.main(["180-odds", "1.40", "3.00", "--sets", "3", "--rate1", "0.30", "--rate2", "0.20",
              "--lijnen", "7.5", "8.5", "--json"])
    d = json.loads(capsys.readouterr().out)
    assert d["sets"] == 3 and d["sigma"] == 0.3 and d["hold"] == 0.6 and d["speler1"] == "speler 1"
    assert d["marktkans_speler1"] == pytest.approx((1 / 1.4) / (1 / 1.4 + 1 / 3.0), abs=1e-6)
    assert [x["lijn"] for x in d["totaal_over_under"]] == [7.5, 8.5]
    assert set(d["meeste_180s"]) == {"speler1", "gelijk", "speler2"}
    assert d["verwacht"]["totaal"] == pytest.approx(d["verwacht"]["legs"] * 0.5, abs=1e-3)


def test_cli_foute_lijn():
    with pytest.raises(SystemExit):
        cli.main(["180-odds", "1.40", "3.00", "--sets", "3", "--rate1", "0.3", "--rate2", "0.2", "--lijnen", "7"])
