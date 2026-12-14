# Offline-lobby med mange boter

`grocerybot practice` lar deg spille mot bare én innebygd motstander. I ranked kan det være opptil
10 spillere, og omstridte ordrer oppstår først når mange vil ha de samme ordrene. Disse skriptene
kjører den offisielle spillmotoren fra den installerte CLI-en, med så mange stoler du vil.

## Bruk

En lobby med 9 kopier av ranked-boten:

```bash
python3 lobby.py oslo 601 $(for i in 0 1 2 3 4 5 6 7 8; do printf "b$i=../grocerybot_v2_town/town_ai.py "; done)
```

Paret sammenligning av en kandidat mot dagens bot. Hver kandidat får en stol mot 8 kopier av dagens bot,
og sammenlignes med dagens bot i samme stol i samme kamp:

```bash
python3 compare.py --base ../grocerybot_v2_town/town_ai.py --cand kandidat.py --seeds 601,602,603
```

- En lobby med 9 boter tar rundt 2 minutter.
- Resultatet er deterministisk: samme by og seed gir samme poeng.
- Grimstad og Molde har ikke nok butikkplasser til 9 spillere. Standardbyene er derfor Bergen, Bodø, Oslo, Tromsø og Trondheim.

## Funn (14. desember 2026)

Test: å hoppe over ordrer der en motstander har kortere kjøretid. Serveren gir en omstridt ordre
til lastebilen med kortest trafikkjustert kjøretid, og alle lastebiler er synlige i tilstanden.
Resultatet er 12 lobbyer i 6 byer, kandidatens stol sammenlignet med samme stol uten endring:

| Variant | Tapte omstridte | Poeng mot dagens bot |
|---|---|---|
| Dagens bot | 320 | 0 |
| Hopper over helt nye ordrer der en rival er raskere | 40 | −1 080 ± 346 (bedre i 2 av 12) |
| Det samme, også for ordrer opptil 3 ticks gamle | 35 | −1 359 ± 442 (2 av 12) |
| Hopper alltid over | 19 | −1 300 ± 477 (2 av 12) |
| Bare hvis rivalen er 1,5 × raskere | 88 | +15 ± 277 (6 av 12) |

Det koster nesten ingenting å tape en omstridt ordre. Kravet avvises, og boten krever en annen
ordre neste tick. Å la være å kreve ordrer en motstander *kunne* ta, taper ordrer som motstanderen
aldri tar. Antall tapte omstridte ordrer er derfor ikke et mål å optimalisere.

I en lobby med 9 boter leverer hver bot rundt 160 ordrer, og bare rundt 150 poeng går tapt på
forsinkelser. Lastebilene står ved butikken rundt 35 % av tiden, med 4,0 ordrer per tur.
Poengene avgjøres altså av volum, ikke av punktlighet.
