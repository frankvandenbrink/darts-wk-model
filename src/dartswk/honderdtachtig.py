"""180s in een WK-wedstrijd: de legverdeling uit het setmodel maal een Poisson per leg.

Koppeling aan het setmodel zoals `dartswk cs-odds`: wedstrijdodds → marktkans zonder marge (proportioneel) →
legverschil d0 met dagvorm σ (d = d0 + σ·z, z ~ N(0, 1), d0 zo dat de wedstrijdkans gelijk blijft aan de
marktkans) → hold-kansen rond `hold` → exacte set-DP met PDC-regels (sets tot 3 legs, beslissende set met twee
legs verschil, sudden death bij 5-5 met doorlopende wissel). Die DP houdt hier ook het aantal gespeelde legs bij,
zodat P(L) exact volgt (per dagvorm-knoop, daarna gewogen gemiddeld zoals in `correctscore`).

180s: bij L legs is X1 ~ Poisson(L·r1) en X2 ~ Poisson(L·r2), onafhankelijk; r1 en r2 zijn het gemiddelde aantal
180s per leg van speler 1 en 2. De verdeling van X1, X2 en X1 + X2 is het mengsel over P(L).

Een nieuw hulpmiddel voor de lol: er is geen terugtest en geen bewijs van een voordeel op de markt.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from . import correctscore as cs

LEGS_SET, LEGS_BESLISSEND = 5, 11   # langste gewone set (3-2) en beslissende set (5-5 + sudden death)


def _winnaar(la: int, lb: int, beslissend: bool):
    """True/False als A/B de set gewonnen heeft bij stand la-lb, anders None."""
    if not beslissend:
        return True if la == 3 else (False if lb == 3 else None)
    if la >= 3 and la - lb >= 2:
        return True
    if lb >= 3 and lb - la >= 2:
        return False
    return None


def _set_legs(pa, pb, a_begint: bool, beslissend: bool, tiebreak: str) -> dict:
    """Kans per (A wint de set, aantal legs) van één set; arrays over d. Regels als `correctscore._set_kans`."""
    uit: dict = {}
    kans = {(0, 0, a_begint): 1.0}
    while kans:
        nieuw: dict = {}
        for (la, lb, a_gooit), p in kans.items():
            pl = pa if a_gooit else pb
            if beslissend and la == 5 and lb == 5:  # sudden-death-leg
                if tiebreak == "bull":
                    pl = 0.5 * (pa + pb)
                for w, q in ((True, pl), (False, 1 - pl)):
                    uit[(w, 11)] = uit.get((w, 11), 0.0) + p * q
                continue
            for na, nb, q in ((la + 1, lb, pl), (la, lb + 1, 1 - pl)):
                w = _winnaar(na, nb, beslissend)
                if w is None:
                    k = (na, nb, not a_gooit)
                    nieuw[k] = nieuw.get(k, 0.0) + p * q
                else:
                    uit[(w, na + nb)] = uit.get((w, na + nb), 0.0) + p * q
        kans = nieuw
    return uit


def max_legs(n: int) -> int:
    return LEGS_SET * (2 * n - 2) + LEGS_BESLISSEND


def _legs_dp(ha: np.ndarray, hb: np.ndarray, n: int, tiebreak: str = "wissel"):
    """P(L) en P(setstand) per d: ha/hb = hold-kansen (arrays). Gemiddeld over wie de bull wint.

    Geeft (legs, standen): legs[i, L] = kans op L legs bij d_i; standen[(sa, sb)][i] = kans op die setstand."""
    m, lmax = len(ha), max_legs(n)
    pa, pb = ha, 1 - hb
    sk = {(ab, bs): _set_legs(pa, pb, ab, bs, tiebreak) for ab in (True, False) for bs in (True, False)}
    legs, standen = np.zeros((m, lmax + 1)), {}
    for a_eerst in (True, False):
        start = np.zeros((m, lmax + 1))
        start[:, 0] = 1.0
        kans = {(0, 0): start}
        for totaal in range(2 * n - 1):
            nieuw: dict = {}
            for (sa, sb), v in kans.items():
                if sa == n or sb == n:
                    nieuw[(sa, sb)] = nieuw.get((sa, sb), 0.0) + v
                    continue
                a_begint = a_eerst if totaal % 2 == 0 else not a_eerst
                for (a_wint, l), q in sk[(a_begint, sa == n - 1 and sb == n - 1)].items():
                    k = (sa + 1, sb) if a_wint else (sa, sb + 1)
                    verschoven = np.zeros_like(v)
                    verschoven[:, l:] = v[:, :-l] * np.asarray(q)[..., None]
                    nieuw[k] = nieuw.get(k, 0.0) + verschoven
            kans = nieuw
        for st, v in kans.items():
            legs += 0.5 * v
            standen[st] = standen.get(st, 0.0) + 0.5 * v.sum(axis=1)
    return legs, standen


@lru_cache(maxsize=4096)
def _legverdeling(p: float, n: int, hold: float, sigma: float, tiebreak: str) -> tuple:
    d0 = cs._d0(p, n, hold, sigma, 0.0, tiebreak)
    ha, hb = cs._holds(np.clip(d0 + sigma * cs._GH_X, cs.D_MIN, cs.D_MAX), hold)
    legs, _ = _legs_dp(ha, hb, n, tiebreak)
    v = (legs * cs._GH_W[:, None]).sum(axis=0)
    return tuple(map(float, v / v.sum()))


def legverdeling(p: float, n: int, hold: float = 0.6, sigma: float = 0.3, tiebreak: str = "wissel") -> np.ndarray:
    """P(L) voor L = 0 .. max_legs(n): kans op L gespeelde legs bij wedstrijdkans p voor speler 1, first to n sets.
    Zelfde koppeling als `correctscore.verdeling` (hold afgerond op 0,005, dagvorm σ, geen momentum)."""
    return np.array(_legverdeling(float(p), n, cs._rond_hold(hold), float(sigma), tiebreak))


def _poisson(lam: np.ndarray, kmax: int) -> np.ndarray:
    """Poisson-kansen P(X = 0..kmax) per rij, voor elke λ in `lam`."""
    lam = np.asarray(lam, dtype=float)
    uit = np.zeros((len(lam), kmax + 1))
    uit[:, 0] = np.exp(-lam)
    for k in range(1, kmax + 1):
        uit[:, k] = uit[:, k - 1] * lam / k
    return uit


def halve_lijnen(mu: float, breedte: int) -> list[float]:
    """Halve lijnen van max(0,5, floor(mu) − breedte − 0,5) t/m ceil(mu) + breedte + 0,5."""
    van, tot = max(0.5, math.floor(mu) - breedte - 0.5), math.ceil(mu) + breedte + 0.5
    return [van + i for i in range(int(tot - van) + 1)]


def _odd(q: float):
    return round(1 / q, 2) if q > 0 else None


def _over_under(pmf: np.ndarray, lijnen) -> list[dict]:
    k = np.arange(len(pmf))
    uit = []
    for x in lijnen:
        over, under = float(pmf[k > x].sum()), float(pmf[k < x].sum())
        uit.append({"lijn": x, "over": round(over, 6), "under": round(under, 6),
                    "odd_over": _odd(over), "odd_under": _odd(under)})
    return uit


def _controleer_lijnen(lijnen) -> list[float]:
    uit = []
    for x in lijnen:
        if x < 0 or (x - 0.5) % 1:
            raise ValueError(f"lijn {x} is geen halve lijn (bijv. 6.5)")
        uit.append(float(x))
    return uit


def bereken(p: float, n: int, rate1: float, rate2: float, sigma: float = 0.3, hold: float = 0.6,
            lijnen=None, tiebreak: str = "wissel") -> dict:
    """Verwachtingen, Over/Under, meeste 180s (3-weg) en 180s per speler, met kansen en eerlijke odds (1/kans)."""
    if rate1 < 0 or rate2 < 0:
        raise ValueError("rates moeten ≥ 0 zijn")
    pl = legverdeling(p, n, hold, sigma, tiebreak)
    L = np.flatnonzero(pl > 1e-15)
    w = pl[L]
    el = float((np.arange(len(pl)) * pl).sum())
    mu1, mu2 = el * rate1, el * rate2
    lam_max = L.max() * max(rate1, rate2, rate1 + rate2)
    kmax = int(lam_max + 12 * math.sqrt(lam_max) + 25)
    p1, p2, pt = _poisson(L * rate1, kmax), _poisson(L * rate2, kmax), _poisson(L * (rate1 + rate2), kmax)
    c1, c2 = p1.cumsum(axis=1), p2.cumsum(axis=1)
    meer1 = float(w @ (p1[:, 1:] * c2[:, :-1]).sum(axis=1))   # P(X1 > X2) = Σ_k P(X1 = k)·P(X2 ≤ k−1)
    meer2 = float(w @ (p2[:, 1:] * c1[:, :-1]).sum(axis=1))
    gelijk = float(w @ (p1 * p2).sum(axis=1))
    lijnen = _controleer_lijnen(lijnen) if lijnen else halve_lijnen(mu1 + mu2, 3)
    return {
        "marktkans_speler1": round(float(p), 6), "sets": n, "hold": cs._rond_hold(hold), "sigma": sigma,
        "tiebreak": tiebreak, "rate1": rate1, "rate2": rate2,
        "verwacht": {"legs": round(el, 4), "speler1": round(mu1, 4), "speler2": round(mu2, 4),
                     "totaal": round(mu1 + mu2, 4)},
        "legverdeling": {str(int(l)): round(float(q), 6) for l, q in zip(L, w) if round(float(q), 6) > 0},
        "totaal_over_under": _over_under(w @ pt, lijnen),
        "meeste_180s": {k: {"kans": round(q, 6), "odd": _odd(q)}
                        for k, q in (("speler1", meer1), ("gelijk", gelijk), ("speler2", meer2))},
        "speler1_over_under": _over_under(w @ p1, halve_lijnen(mu1, 1)),
        "speler2_over_under": _over_under(w @ p2, halve_lijnen(mu2, 1)),
    }


# --------------------------------------------------------------------------- tabel

def _nl(x, cijfers: int = 2) -> str:
    return f"{x:.{cijfers}f}".replace(".", ",")


def _kans(q: float) -> str:
    return f"{q * 100:.1f}%".replace(".", ",")


def _odd_tekst(o) -> str:
    return _nl(o) if o is not None else "–"


def _ou_tabel(titel: str, rijen: list[dict]) -> list[str]:
    uit = [titel, f"{'lijn':>7} {'over':>8} {'odd':>7} {'under':>8} {'odd':>7}"]
    for r in rijen:
        uit.append(f"{_nl(r['lijn'], 1):>7} {_kans(r['over']):>8} {_odd_tekst(r['odd_over']):>7} "
                   f"{_kans(r['under']):>8} {_odd_tekst(r['odd_under']):>7}")
    return uit


def tabel(res: dict, speler1: str = "speler 1", speler2: str = "speler 2") -> str:
    """Nette Nederlandse tabel (komma als decimaalteken) van de uitkomst van `bereken`."""
    v, m = res["verwacht"], res["meeste_180s"]
    breed = max(len(speler1), len(speler2), len("gelijk"))
    regels = [
        f"180-model: {speler1} – {speler2}, first to {res['sets']} sets",
        f"Marktkans {speler1} (zonder marge): {_nl(res['marktkans_speler1'], 3)} · hold {_nl(res['hold'])} · "
        f"dagvorm σ {_nl(res['sigma'], 1)}",
        f"180s per leg: {speler1} {_nl(res['rate1'])} · {speler2} {_nl(res['rate2'])}",
        "",
        f"Verwacht aantal legs: {_nl(v['legs'], 1)}",
        f"Verwachte 180s: {speler1} {_nl(v['speler1'], 1)} · {speler2} {_nl(v['speler2'], 1)} · "
        f"totaal {_nl(v['totaal'], 1)}",
        "",
        *_ou_tabel("Totaal 180s, over/under", res["totaal_over_under"]),
        "",
        "Meeste 180s (3-weg)",
        f"{'':<{breed}} {'kans':>8} {'odd':>7}",
    ]
    for sleutel, naam in (("speler1", speler1), ("gelijk", "gelijk"), ("speler2", speler2)):
        regels.append(f"{naam:<{breed}} {_kans(m[sleutel]['kans']):>8} {_odd_tekst(m[sleutel]['odd']):>7}")
    regels += ["", *_ou_tabel(f"180s {speler1}, over/under", res["speler1_over_under"]),
               "", *_ou_tabel(f"180s {speler2}, over/under", res["speler2_over_under"]),
               "", "Eerlijke odd = 1/kans, zonder marge. Nieuw hulpmiddel voor de lol: geen terugtest, "
                   "geen bewezen voordeel. Geen advies. 18+."]
    return "\n".join(regels)
