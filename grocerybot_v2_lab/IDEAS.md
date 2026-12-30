# Idéer som allerede er målt

**Les denne før du foreslår noe nytt.** Samme idé er flere ganger blitt foreslått på nytt, sist samlet fordeling 26.12.
± er standardfeil. Tallene er mot ranked-boten slik den var da testen ble kjørt, i simulatoren.

| Idé | Status | Målt | Kilde |
|---|---|---|---|
| Hopp over ordrer en rival trolig vinner | Forkastet | Plass 2,29 → 2,71 og 2,64 (14 lobbyer). Mot Reference-boter +176 ± 224, ikke påvist | `KONTROLL.md`, 18.12 og 21.12 |
| Velg bil etter hvem som vinner kappløpet | Forkastet | +8 ± 138 og −17 ± 256 (14 par hver) | grenen `cursor/race-aware-claim-fc0e` |
| Plukk varer på forhånd / reservelager | Forkastet | −900 til −1 350, senere −217 ± 115 (48 par) med bedre styring | `KONTROLL.md`, `stock/README.md` |
| Kø ved kaia (pitstopp) | Forkastet | +332 ± 122, så −173 ± 141 på nye seeds | grenen `cursor/dock-pitstop-c75f` |
| Fordel ordrer på alle bilene samlet (`glob1`) | Forkastet | −143 ± 212 (rotasjonstest, 10 blokker, før «mindre kresen») | `next_trip/README.md` |
| Bestill neste tur på hjemveien | I boten | Biler på vei hjem krever ordrer, og robotene begynner å plukke | `town_ai.py` |
| Raskeste vei i tid, begge veier | I boten | Tar hensyn til trafikk og stengte veier | `Roads.fastest`, `routes` |
| Rushbonus i ordrevalg og stopprekkefølge | I boten | Bonusen regnes ved ankomst | `points` |
| Hold bilen igjen så den treffer rushtiden | Forkastet uten bygging | Tak: +12 per kamp med dagens pris på biltid, se under | `stock/rush_wait.py` |
| Siste ordre må rekkes 8 tikk før slutt | Forkastet | −23 ± 84 | `next_trip/README.md` |
| Gratis biltid på siste tur | Forkastet | −521 ± 79 | `next_trip/README.md` |
| Lær laste- og turtid av egne turer (`learn1`) | Forkastet | +55 ± 154 (24 par), under kravet på +150 | `stock/TIME.md` |
| Lastetid ut fra hvor robotene står (`eta1`) | Forkastet | −182 ± 203 (24 par) mot dagens bot, +350 ± 265 (10 par) mot den forrige | `stock/TIME.md` |
| Rett kjøretiden når veier er stengt | Forkastet uten bygging | Turene varte 1,065 × anslått tid med stengt vei (129 turer), 1,075 × uten (1 073 turer utenom rush) | Meldt av økta «Grocerybot v2 AI» 26.12, 42 kamper, seeds 3101–3106, ikke kontrollert her |
| Fast tillegg på turtiden (+1 eller +3 tikk hjem) | Forkastet | +11 ± 114 og −5 ± 108 (28 par hver) | Meldt av økta «Grocerybot v2 AI» 26.12, seeds 3201–3204, ikke kontrollert her |
| Enda mindre kresen (`min_trip` −240 eller −400, også med `min_gain` −20) | Forkastet | −662 ± 195, −792 ± 189 og −942 ± 224 i blandet liga (28 par hver). Vant bare mot kopier av ranked-boten | `next_trip/FIELD.md` |
| Bytt til opplegget i Oskar Strands v6 (samlet fordeling, tom bil tar alltid en ordre, plukk rett før bilen er inne) | Forkastet | −973 til −1 810 i tre lobbyer (57 par) | `next_trip/RIVAL.md` |
| Ledige roboter venter i midtgangen (`h // 2`) | Forkastet | +34 ± 114 mot kopier (58 par), +69 ± 169 blandet (28) | `next_trip/PARK_MIDDLE.md` |
| Lastetid ved å følge hver robot (`walk`) | Lagt bort | Bommer 18 % mindre enn dagens anslag, kravet var 20 %; ikke spilt | `stock/TIME.md` |
| Trafikkstyring for robotene | I boten siden 24.12 | +1 192 ± 179 (29 par) | grenen `claude/robot-traffic` |
| Gangavstand (BFS) i stedet for luftlinje i valg av robot, hylle og plukkecelle | Forkastet | −704 ± 343 (4 par, eksplorativ), bedre i 1 av 4 | PR #29, grenen `codex/loading-distance` |
| Plukkdeling: varen til roboten som når kaia først (K = 8 / 12 ledige) | Forkastet | −1 206 ± 282 og −1 159 ± 323 (14 par hver) | `KONTROLL.md`, 23.12 (PR #31) |
| Flerstart (`ms6`): bygg turen fra de seks beste startordrene | Forkastet | Strøk i kontrollen: +239 ± 128 (65 par), 9 spillere −231 ± 216 | `order_value/README.md` (PR #34) |
| `robot_cost` 0,1 / 0,6 / 1,0 (i dag 0,3) | Forkastet | Ingen variant over 0 i begge ligaer (10 par per liga) | `KONTROLL.md`, 26.12 |
| «Forsvar eget område» bare med 7 eller flere spillere | Forkastet | −11 ± 160 (30 par, 9 spillere), +335 ± 131 dagen før var støy | `KONTROLL.md`, 26.12 |
| Reservebil for nære ordrer | Forkastet uten bygging | Tak ~9 ordrer per kamp; boten velger dem bort selv, og «forsvar eget område» ga ingenting | `KONTROLL.md`, 26.12 |
| Gi tilbake ulastede ordrer på siste tick | Forkastet uten bygging | +14 ± 2 per kamp (56 kamper, eksakt kontrafaktisk), bedre plass i 4 av 440 | Meldt av økta «Grocerybot v2 AI» 27.12, seeds 3601–3608 |
| Robotvalg etter hvilken kai varen skal til (`bay`), også med kortere venting på full bil, 5 → 3 tikk (`bayr3`) | Forkastet | Blandet liga +45 ± 183 og +19 ± 163 (28 par hver), alene −74 ± 115 og +14 ± 98 (35 par hver) | PR #32, grenen `cursor/pick-bay-aware-66cc`, mot boten fra 23.12 |
| Biler på vei hjem (høyst 10 tikk unna) velger ordrer først | Forkastet 30.12 | Strøk i bekreftelsen: kopier +149 ± 101 (58 par, kravet var +300), blandet +48 ± 142 (28 par). Kaitid ned 0,8 tikk, men like mange leveringer. Sorteringen (45 par) hadde vist +297 ± 126 | `homeward/`, `bekreft/planer/hjem/` |
| Biler som alt har ordrer, velger før tomme biler (fullere turer) | Forkastet 29.12 | +115 ± 158 (30 par): kopier +321 ± 235, blandet −91 ± 205. Ettordresturer 26 → 6 mot kopier, men levert 168 → 170 og flere tomme biler | Utforskende sortering i kontrolløkta, seeds 92001–92003 |

## Rushtid (26.12)

I 128 simulerte kamper med dagens bot leverer vi 27 % av ordrene i rushtiden, som er 24 % av kampen, og får 1 121 bonuspoeng.
`rush_wait.py` flytter hver tur 0–30 tikk senere med fasit i hånd. Med 7 poeng per biltikk er gevinsten **+12 poeng per kamp**
(± 1). Selv om ventingen var gratis, ville den vært +207 (± 7), altså under kravet på +300.
