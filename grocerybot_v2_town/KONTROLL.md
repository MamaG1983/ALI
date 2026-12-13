# Uavhengig kontroll – town_ai.py

Målt 13.12.2026 med den offisielle v2-motoren (`grocerybot.pyz` 0.1.0+58ced8f65bec,
SHA-256 974111109173…) via `grocerybot benchmark`, medium, mot innebygd `reference`.
Kontrollseedene er holdt utenfor repoet og er ikke brukt i utviklingen.

## Kongsberg, 10 seeds

| | town_ai.py | ai.py (grocerybot_v2/) | reference |
|---|---:|---:|---:|
| Snitt | 18 311 | 17 490 | 8 719 |
| Dårligste | 12 496 | 15 332 | 7 804 |
| Levert / i tide | 138 / 77 | 135 / 40 | 71 / 31 |
| Bommede ticks, krasj | 0, 0 | 0, 0 | – |

## Andre byer (ranked spilles i tilfeldig by), 3 seeds hver

| By | town_ai.py | ai.py |
|---|---|---|
| Bergen | 16 930 / 15 560 / 16 100 | 13 150 / 9 150 / 13 180 |
| Trondheim | 7 970 / 17 670 / 17 530 | 12 040 / 14 880 / 13 900 |
| Tromsø | 17 690 / 17 700 / 8 350 | 13 980 / 15 080 / 14 010 |
| Snitt | 15 060 | 13 260 |

## Kjent svakhet

I omtrent 1 av 6 kamper kollapser poengsummen til rundt reference-nivå. Matchrapporten
viser da at tiden går til plukking/lasting og lastede lastebiler som venter ved butikken
(2 400–3 800 ticks), ikke til kjøring. Sannsynlig årsak: robotene låser hverandre på
butikkgulvet. Dette er neste forbedring; nye versjoner måles på nye skjulte seeds.

Ikke testet: kamper mot flere ekte motstandere.
