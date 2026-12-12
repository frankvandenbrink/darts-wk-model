"""Opdrachtregel: dartswk fetch | fetch-events | dataset | terugtest | vergelijk | experimenten | cs-odds | 180-odds."""
from __future__ import annotations

import argparse
import sys

from . import config
from .modellen import MODELLEN


def _fetch(a):
    from .bronnen import fetch
    fetch(a.jaren)


def _fetch_events(a):
    from .bronnen import fetch_orakel_events
    fetch_orakel_events(a.kalenderjaren)


def _vergelijk(a):
    from .terugtest import schrijf
    from .vergelijk import markdown, vergelijk
    v = vergelijk()
    md = markdown(v)
    fj, fm = schrijf("vergelijking", v, md)
    print(md)
    print(f"geschreven: {fj}, {fm}")


def _experimenten(a):
    import json

    from .experimenten import draai, markdown, samenvoegen
    v = draai(a.ids)
    map_ = config.resultaten_map()
    map_.mkdir(parents=True, exist_ok=True)
    fj, fm = map_ / "experimenten.json", map_ / "experimenten.md"
    if a.ids:
        v = samenvoegen(v, fj)
    fj.write_text(json.dumps(v, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    fm.write_text(markdown(v), encoding="utf-8")
    print(f"geschreven: {fj}, {fm}")


def _dataset(a):
    from .dataset import schrijf_wiki_csv
    for j in a.jaren:
        fn, meld = schrijf_wiki_csv(j)
        print(f"WK{j}: {fn}")
        for m in meld:
            print("  -", m)


def _terugtest(a):
    from .terugtest import (laad, markdown_terugtest, markdown_walk_forward, schrijf, terugtest,
                            walk_forward)
    if a.walk_forward:
        jaren = a.jaren
        data, meld = laad(jaren)
        _meld(meld)
        wf = walk_forward(a.model, jaren, data)
        md = markdown_walk_forward(wf)
        fj, fm = schrijf(f"walkforward_{a.model}", wf, md)
    else:
        if not a.train or not a.test:
            sys.exit("geef --train en --test, of --walk-forward")
        if set(a.train) & set(a.test):
            sys.exit("train en test overlappen")
        data, meld = laad(a.train + a.test)
        _meld(meld)
        t = terugtest(a.model, a.train, a.test, data)
        md = markdown_terugtest(t)
        naam = f"terugtest_{a.model}_train{'-'.join(map(str, a.train))}_test{'-'.join(map(str, a.test))}"
        fj, fm = schrijf(naam, t, md)
    print(md)
    print(f"geschreven: {fj}, {fm}")


def _cs_odds(a):
    from .correctscore import standen, verdeling
    from .evaluatie import markt_proportioneel
    p = markt_proportioneel(a.odd1, a.odd2)
    v = verdeling(p, a.sets, a.hold, a.sigma, a.kappa, a.tiebreak)
    print(f"Marktkans speler 1 (zonder marge): {p:.3f}; first to {a.sets} sets")
    print(f"{'stand':>6} {'kans':>7} {'eerlijk':>8} {'min. odd (+' + format(a.buffer, '.0%') + ')':>16}")
    for st in standen(a.sets):
        q = v[st]
        print(f"{st[0]}-{st[1]:<4} {q:7.1%} {1 / q:8.2f} {(1 + a.buffer) / q:16.2f}")
    return 0


def _odds_180(a):
    import json

    from .evaluatie import markt_proportioneel
    from .honderdtachtig import bereken, tabel
    p = markt_proportioneel(a.odd1, a.odd2)
    try:
        res = bereken(p, a.sets, a.rate1, a.rate2, a.sigma, a.hold, a.lijnen)
    except ValueError as fout:
        sys.exit(f"fout: {fout}")
    if a.json:
        print(json.dumps({"speler1": a.speler1, "speler2": a.speler2, "odd1": a.odd1, "odd2": a.odd2, **res},
                         indent=1, ensure_ascii=False))
    else:
        print(tabel(res, a.speler1, a.speler2))
    return 0


def _meld(meld):
    for j, ms in meld.items():
        r = f"WK{j}: " + ("; ".join(ms) if ms else "geen meldingen")
        print(r)


def main(argv=None):
    alle = sorted(config.JAREN)
    p = argparse.ArgumentParser(prog="dartswk", description="Terugtest dartsmodel PDC WK (hobbyproject, geen advies)")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="haal Wikipedia en Dartsorakel-aggregaten op naar data/cache/ (geen Oddsportal)")
    f.add_argument("--jaren", type=int, nargs="+", default=alle, choices=alle)
    f.set_defaults(func=_fetch)

    e = sub.add_parser("fetch-events", help="haal Dartsorakel-evenementen en resultaatpagina's op (voor de rating)")
    e.add_argument("--kalenderjaren", type=int, nargs="+", default=[2022, 2023, 2024, 2025])
    e.set_defaults(func=_fetch_events)

    d = sub.add_parser("dataset", help="schrijf data/wedstrijden_WK<jaar>.csv (alleen Wikipedia)")
    d.add_argument("--jaren", type=int, nargs="+", default=alle, choices=alle)
    d.set_defaults(func=_dataset)

    t = sub.add_parser("terugtest", help="stem af op train, toets op test (of walk-forward)")
    t.add_argument("--model", default="vorm", choices=sorted(MODELLEN))
    t.add_argument("--train", type=int, nargs="+", choices=alle)
    t.add_argument("--test", type=int, nargs="+", choices=alle)
    t.add_argument("--walk-forward", action="store_true", help="voor elk jaar t: afstemmen op jaren < t, toetsen op t")
    t.add_argument("--jaren", type=int, nargs="+", default=alle, choices=alle, help="jaren voor walk-forward")
    t.set_defaults(func=_terugtest)

    v = sub.add_parser("vergelijk", help="alle modellen over alle splits -> resultaten/vergelijking.*")
    v.set_defaults(func=_vergelijk)

    x = sub.add_parser("experimenten", help="draai het experimentregister -> resultaten/experimenten.*")
    x.add_argument("--ids", nargs="+", help="alleen deze experimenten (bijv. E014 E015); standaard alles")
    x.set_defaults(func=_experimenten)

    c = sub.add_parser("cs-odds", help="eerlijke correct-score-odds (sets) uit de wedstrijdodds")
    c.add_argument("odd1", type=float, help="odd speler 1 (wedstrijdwinnaar)")
    c.add_argument("odd2", type=float, help="odd speler 2")
    c.add_argument("--sets", type=int, required=True, help="sets nodig om te winnen (R1/R2 3, R3/R4 4, KF 5, HF 6, F 7)")
    c.add_argument("--hold", type=float, default=0.6)
    c.add_argument("--sigma", type=float, default=0.0, help="dagvorm-spreiding (E030)")
    c.add_argument("--kappa", type=float, default=0.0, help="momentum tussen sets (E035)")
    c.add_argument("--tiebreak", choices=["wissel", "bull"], default="wissel",
                   help="sudden-death-leg bij 5-5: wissel volgen of opnieuw om de bull (E036)")
    c.add_argument("--buffer", type=float, default=0.10, help="vereiste voorsprong boven eerlijk (standaard 10%%)")
    c.set_defaults(func=_cs_odds)

    h = sub.add_parser("180-odds", help="eerlijke 180-odds (totaal, meeste 180s, per speler) uit de wedstrijdodds")
    h.add_argument("odd1", type=float, help="odd speler 1 (wedstrijdwinnaar)")
    h.add_argument("odd2", type=float, help="odd speler 2")
    h.add_argument("--sets", type=int, required=True, help="sets nodig om te winnen (R1/R2 3, R3/R4 4, KF 5, HF 6, F 7)")
    h.add_argument("--rate1", type=float, required=True, help="gemiddeld aantal 180s per leg van speler 1")
    h.add_argument("--rate2", type=float, required=True, help="gemiddeld aantal 180s per leg van speler 2")
    h.add_argument("--sigma", type=float, default=0.3, help="dagvorm-spreiding (standaard 0.3, zoals bij cs-odds)")
    h.add_argument("--hold", type=float, default=0.6)
    h.add_argument("--lijnen", type=float, nargs="+", help="eigen halve lijnen voor totaal 180s (bijv. 6.5 7.5)")
    h.add_argument("--speler1", default="speler 1", help="naam speler 1 in de tabel")
    h.add_argument("--speler2", default="speler 2", help="naam speler 2 in de tabel")
    h.add_argument("--json", action="store_true", help="uitvoer als JSON-object")
    h.set_defaults(func=_odds_180)

    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
