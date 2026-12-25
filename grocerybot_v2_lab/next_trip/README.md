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
