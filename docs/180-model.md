# 180-model (nieuw, WK 2026/27)

> **Nieuw hulpmiddel voor de lol. Geen terugtest, geen bewijs van een voordeel op de markt. Geen advies. 18+.**

Vraag: hoeveel 180s vallen er naar verwachting in een WK-wedstrijd, wie gooit er de meeste, en welke eerlijke odds
horen daarbij? Code: `src/dartswk/honderdtachtig.py`, opdracht `dartswk 180-odds`.

## Idee in twee stappen

1. **Hoeveel legs?** Het aantal 180s hangt vooral af van hoe lang de wedstrijd duurt. Het correct-score-model
   ([correct-score.md](correct-score.md)) rekent al exact uit hoe een wedstrijd in sets verloopt; dezelfde DP houdt
   nu ook het aantal gespeelde legs bij. Dat geeft de volledige kansverdeling P(L) van het aantal legs L.
2. **Hoeveel 180s per leg?** Per speler een vast gemiddelde r (180s per gespeelde leg). Bij L legs is het aantal
   180s van speler 1 Poisson-verdeeld met gemiddelde L·r1, van speler 2 met L·r2, onafhankelijk van elkaar. Het
   eindresultaat is het mengsel over P(L) (leg-gewogen Poisson-mengsel).

## Koppeling aan het setmodel (zoals `cs-odds`)

- Wedstrijdodds → marktkans zonder marge (proportionele normalisatie, `evaluatie.markt_proportioneel`).
- Marktkans → legverschil d0, met dagvorm: d = d0 + σ·z, z ~ N(0, 1), standaard σ 0,3 (E030). d0 is zo gekozen dat
  de wedstrijdkans gelijk blijft aan de marktkans (`correctscore._d0`, dezelfde bisectie als `cs-odds`).
- d → hold-kansen rond hold 0,60 (afgerond op 0,005, zoals `cs-odds`).
- Exacte set-DP met PDC-regels: sets tot 3 legs, beslissende set met twee legs verschil, sudden death bij 5-5 met
  doorlopende wissel (tie-break 'wissel'), wisselende beginner per leg en per set, gemiddeld over wie de bull wint.
  Geen momentum (κ 0), net als de standaard van `cs-odds`.
- De leg-DP rekent per dagvorm-knoop (15 Gauss-Hermite-knopen) exact en middelt daarna met de bijbehorende
  gewichten. De setstanden die er tussendoor uitkomen, vallen samen met `cs-odds` (getest tot op 0,0002; het
  kleine verschil komt van de interpolatie in `correctscore`).

Ter oriëntatie, het verwachte aantal legs volgens het model (σ 0,3, hold 0,60):

| Kans favoriet | first to 3 | first to 4 | first to 5 | first to 6 | first to 7 |
|---|---|---|---|---|---|
| 50% | 16,9 | 23,4 | 30,0 | 36,7 | 43,4 |
| 70% | 16,5 | 22,8 | 29,3 | 35,8 | 42,4 |
| 90% | 14,7 | 20,5 | 26,3 | 32,2 | 38,2 |

Hoe groter de favoriet, hoe korter de wedstrijd en hoe minder 180s in totaal.

## Wat eruit komt

- Verwacht aantal legs E[L] en verwachte 180s: speler 1 E[L]·r1, speler 2 E[L]·r2, totaal E[L]·(r1 + r2).
- **Totaal 180s over/under** met kans en eerlijke odd (1/kans) voor halve lijnen van max(0,5, floor(μ) − 3,5) t/m
  ceil(μ) + 3,5, of voor eigen lijnen (`--lijnen 6.5 7.5`).
- **Meeste 180s, 3-weg**: speler 1 / gelijk / speler 2.
- **180s per speler over/under** voor de halve lijnen rond μ1 en μ2 (floor(μ) − 1,5 t/m ceil(μ) + 1,5).

## Gebruik

```bash
dartswk 180-odds ODD1 ODD2 --sets N --rate1 R1 --rate2 R2 [--sigma 0.3] [--hold 0.6] [--lijnen 6.5 7.5 ...] \
    [--speler1 NAAM] [--speler2 NAAM] [--json]
```

De rates vul je zelf in: het gemiddelde aantal 180s per gespeelde leg van elke speler, uit een statistiekbron die
je zelf raadpleegt. Het model haalt niets op. Standaard komt er een tabel met komma's; met `--json` een JSON-object
(inclusief de volledige legverdeling).

Voorbeeld met verzonnen rates (0,30 en 0,20 per leg) en odds 1,40 / 3,00 in first to 3:
`dartswk 180-odds 1.40 3.00 --sets 3 --rate1 0.30 --rate2 0.20` geeft onder meer een verwacht aantal legs van
16,5, verwacht 8,3 180s in totaal en voor 'meeste 180s' 65,1% / 12,5% / 22,5%.

## Aannames en beperkingen

- **Geen terugtest.** Er zijn geen historische 180-odds en geen 180-telling per wedstrijd in de repo. Of het model
  goed gekalibreerd is, weten we niet; van een voordeel op de markt is geen enkel bewijs.
- **Rate vast per speler.** In werkelijkheid hangt het aantal 180s per leg af van de tegenstander, de vorm van de
  dag en het tempo. Dagvorm zit wel in de legverdeling, maar niet in de rates: een speler in vorm wint meer legs
  én gooit vermoedelijk meer 180s. Die samenhang ontbreekt.
- **Poisson per leg** gaat uit van 'zeldzame, onafhankelijke' 180s. Is de spreiding in werkelijkheid groter
  (overdispersie), dan zijn de kansen in de staarten (veel of weinig 180s) te klein.
- **Onafhankelijk tussen spelers** gegeven het aantal legs.
- **Regels van de bookmaker.** Bij 'meeste 180s' kan gelijk spel een eigen uitkomst zijn of de inzet terug geven;
  vergelijk de eerlijke odds altijd met de regels van de markt. Eerlijke odds zijn zonder marge; een echte odd
  ligt daar normaal onder.

## Tests

`tests/test_honderdtachtig.py`: P(L), over + under per lijn en de 3-weg tellen op tot 1; de setstanden uit de leg-DP
zijn gelijk aan de exacte set-DP en aan `cs-odds`; gelijke spelers met gelijke rates geven gelijke kansen op meeste
180s; een hogere rate geeft een hogere kans op meeste 180s; de verwachting van het totaal is E[L]·(r1 + r2); de
CLI geeft een tabel en geldige JSON.
