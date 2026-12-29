# town_ai: rettet versjon (kandidat for ranked)

`town_ai.py` bygger på `town_ai.py` fra den evaluerte MamaG-pakken. Originalen ligger i
`town_ai_original.py`, og `changes.diff` viser alle endringer.

## Endringer

1. **Deterministisk.** Forhåndsberegningen av veiavstander kjørte i en bakgrunnstråd, og
   planleggingen hadde en tidsgrense målt i veggklokketid. Derfor kunne samme seed gi
   12 496 i én kjøring og 17 061 i en annen. Nå går forhåndsberegningen i steg på
   12 adresser per tick (`TA_STEPS`), og tidsgrensen er slått av. Samme seed gir nå
   samme resultat hver gang.
2. **Roboter venter utenfor lastecellene** når lastebilen deres er ute (`TA_WAIT`).
   Det fjernet kollapsene som ble rapportert i evalueringen (Kongsberg 50243,
   Trondheim 50021 og Tromsø 50243).
3. **Vakthund for utsending** (`TA_STALL=20`). Får en lastebil som står ved butikken
   ingen nye varer lastet på 20 ticks, kjører den med de ordrene som er klare. Ordrer
   som ikke er påbegynt, frigjøres.
4. **Vakthund for roboter** (`TA_RWD=6`). En robot med oppdrag som har stått på samme
   celle i 6 ticks, går tilfeldige skritt i 3 ticks. Det løser fastlåste situasjoner der
   roboter står i en blindgate og venter på hverandre (dokumentert i Bergen 204: tre
   roboter tok skrittet frem og tilbake i over 500 ticks).

## Resultater (offline, Medium, alene, CLI 0.1.0+58ced8f65bec)

99 seeds i alle 8 byer:

- Tuning: Kongsberg 101–105 og 201–205, de andre byene 101–102 og 201–205.
- Kontroll: alle byer 301–305.

| Bot | Snitt | Median | sd | Verste | < 13 000 | < 11 000 |
|---|---|---|---|---|---|---|
| **town_ai (denne)** | **17 010** | 17 069 | 1 048 | 13 882 | 0 | 0 |
| uten vakthunder | 16 601 | 16 877 | 1 889 | 3 141 | 3 | 1 |
| v2_fleet/ai_fleet | 15 710 | 15 938 | 1 844 | 3 222 | 2 | 1 |

- **Kontrollen alene** (40 seeds): snitt 17 128, verste 15 125.
- **Mot ai_fleet** på alle 99: +1 300 i snitt.
- **Tid:** tregeste svar 255 ms, 0 tapte ticks.
- **Determinisme:** Kongsberg 50243 to ganger gir 16 896 begge ganger.

En annen variant flyttet roboter som hadde tatt et sidesteg, men den skapte nye
fastlåsinger i Oslo og Grimstad og ble forkastet.

## Begrensninger

- Ikke testet med mer enn 2 spillere, fordi offline-verktøyet støtter maks 2. Ranked kan ha opptil 10.
- Vakthundene ble laget etter å ha sett på kollapsene i tuningsettet. 2 av de 40
  kontrollseedene (Bergen 303 og Oslo 302) ble brukt i en stikkprøve under utviklingen.
- Bergen er fortsatt svakest (rundt 14 800).
