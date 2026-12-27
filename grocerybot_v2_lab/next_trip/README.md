# Er boten for kresen?

Forsøk på strukturelle forbedringer av ranked-boten (`grocerybot_v2_town/town_ai.py`, `00522e0`). **Ranked-boten er uendret.**

## Krav, låst 25.12 før den vanlige testen ble startet

Kandidaten velges i rotasjonstesten (alle varianter i samme kamp, seeds 2101–2122). Deretter spilles den mot ranked-boten
med **nye** seeds (2201 og oppover) i den vanlige parede testen:

- 9 spillere (`m9`) og 8 spillere (`mixed`): Bergen, Bodø, Oslo, Tromsø og Trondheim
- 5 spillere (`mixed`): Grimstad og Molde

Den består bare hvis snittet er **minst +300 poeng, minst 2 standardfeil over null, og ikke negativt i noen av de tre lobbystørrelsene**.
Etterpå kommer uavhengig kontroll i kontrolløkta, og så brukerens godkjenning. Ingen ranked-kamper brukes som test.

**Valgt kandidat (før testen): `N+trip-80+idle0`.** To tall i `town_ai.py`: laveste verdi av en første ordre til en tom bil
(`min_trip`) fra 0 til −80, og ventetiden for en ferdig lastet bil fra 5 tikk til 0. Omfang: 9 spillere 30 par, 8 spillere 30 par, 5 spillere 20 par.

## Resultat i den vanlige testen: bestått

Alle 80 par, mot `00522e0`. Hvert par står i `standard_pairs.csv`.

| Lobby | Par | Diff | Bedre i | Dårligste |
|---|---:|---:|---:|---:|
| 9 spillere | 30 | +667 ± 141 | 26 | −1 429 |
| 8 spillere | 30 | +424 ± 193 | 22 | −2 735 |
| 5 spillere (Grimstad, Molde) | 20 | +389 ± 142 | 14 | −494 |
| **Alle** | **80** | **+506 ± 96** | **62** | −2 735 |

Bilene står 19,0 tikk ved kaia mot 24,3, kjører 48,2 turer mot 44,6 og leverer 186,2 ordrer mot 182,1.
Svakhet: uleverte ordrer på slutten øker fra 3,3 til 3,9 per kamp. I den dårligste kampen var det 10 mot 3.

**Mangler:** brukerens godkjenning. Motstanderne er våre egne varianter og `ReferenceBot`,
ikke de ekte rivalene. Gevinsten i ranked kan derfor bli en annen.

## Uavhengig kontroll: bestått, med knapp margin

Målt av kontrolløkta med egne seeds, meldt 25.12 kl. 14:14. Kravet var det samme og låst på forhånd.

| Lobby | Par | Diff |
|---|---:|---:|
| 9 spillere | 60 | +507 ± 135 |
| 5 spillere (alle byer) | 70 | +133 ± 111 |
| **Alle** | **130** | **+306 ± 88**, bedre i 82 |

- Begge testene samlet, vektet etter antall par: +382 ± 66 over 210 par.
- Grimstad spriker: −429 ± 272 i kontrollen (10 par), +598 ± 215 her (10 par). Det er uavklart.
- Uleverte ordrer 3,48 mot 4,29 per kamp.
- Direkte mot PR 39, samme kamper: +307 ± 110 over 76 par.
- Kontrolløkta målte svartid på maks 0,75 s mot 0,60 s for ranked-boten. Med botens eget tidsbudsjett og to kamper samtidig
  er tregeste tikk her 0,07 s for begge (Trondheim 2205, 9 spillere), så forskjellen skyldes trolig last på maskinen.

## Hvordan den ble valgt (rotasjonstesten)

Alle varianter spiller i samme kamp og bytter plass. Tallene er styrke mot hverandre, ikke poeng i en ranked-lobby.
Hver test har 10 blokker (fem byer, to seeds).

| Variant | Diff mot ranked-boten | Bedre i |
|---|---:|---:|
| Første ordre ned til −40 | +412 ± 118 | 9 |
| Første ordre ned til −80 | +584 ± 85 og +493 ± 102 | 10 og 9 |
| Første ordre ned til −160 | +529 ± 143 | 9 |
| −80, og kjør straks bilen er lastet (**valgt**) | **+1 042 ± 76** | 10 |
| −80, og robotene venter ved hyllene | +701 ± 80 | 10 |
| Valgt + robotene ved hyllene | +976 ± 85 | 10 |
| PR 39 (nærområdet vårt først), samme kamper som raden over | +389 ± 106 | 10 |

Raden over PR 39 slo PR 39 med 587 ± 98 i de samme kampene. Den valgte varianten er ikke målt direkte mot PR 39.

## Forkastet

| Idé | Resultat |
|---|---|
| Nye ordrer må rekkes 8 tikk før slutt | −23 ± 84 oppå kandidaten |
| Gratis biltid på siste tur | −521 ± 79 oppå kandidaten |
| Fordele ordrer på alle bilene samlet (`glob1`) | −143 ± 212 |
| Vente på et godt hjørne på vei hjem (`scout/`) | +161 ± 124 med én bil, +90 ± 52 med to: ikke påvist |
| Full pris på tid ved kaia (`w1`) | −1 750 ± 320 (9 par, vanlig test) |
| Bestille neste tur før bilen er hjemme | tavla er nesten tom, så det er lite å bestille |
