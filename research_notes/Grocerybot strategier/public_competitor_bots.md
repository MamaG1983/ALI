# Public competitor bots and strategy write-ups for Grocery Bot (grocerybot.no)

Research date: 2026-12-25 (UTC). Sources: GitHub repo and code search (`gh search repos`, `gh search code`), shallow clones of public repos, Firecrawl web search, grocerybot.no pages, PyPI and npm registry lookups. No query mentioned our team or our bot.

Context on game versions, needed to read the sources:
- **v1** was the NM i AI 2026 warm-up (Feb–Mar 2026, app.ainm.no / game.ainm.no). Robots carry items to a `drop_off`. There are no trucks, and a completed order gives +5. — [Oskar-Strand RULES.md](https://github.com/Oskar-Strand/grocerybot/blob/main/RULES.md)
- **Intermediate "trucks" ruleset**, seen on grocerybot.no around Oct–Nov 2026: solo "stores" (Easy…Nightmare), trucks that hold one order and leave for 8–27 rounds, a `hello`/`game_state` protocol, a 50-game daily allowance and a best-score leaderboard per store. — [emilieklaussen PROTOCOL.md/NOTES.md](https://github.com/emilieklaussen/grocerybot)
- **Current v2 "town" game**: 20 robots, 5 trucks, a real town map, an order pool shared by all players, 600 ticks, ranked at 15:00/19:00. — [How to play](https://grocerybot.no/how-to-play)

## Which public repositories, gists, notebooks or packages contain Grocery Bot bots?

### Takeaway
Only **one public repository targets the current v2 town game: Oskar-Strand/grocerybot** (MIT, 2026-12-21 to 2026-12-23). It is very detailed, with code, a simulator and a paired-experiment log. Three more public sources cover the intermediate trucks ruleset: emilieklaussen/grocerybot, ingin97/grocerybot-replays, and aleamu27/grocerybot (now 404). A handful of repos are v1 warm-up bots. I found no gists, Kaggle or Hugging Face notebooks, or PyPI/npm packages. **Our own repo MamaG1983/ALI is public and is indexed by GitHub code search.**

### Cited Findings
**v2 town game**
- **Oskar-Strand/grocerybot.** The description reads "Bot til Grocery Bot, NM i AI". MIT license, created 2026-12-21, last commit 2026-12-23 ("ai.py er nå v6"). Written in Python with no dependencies beyond the official client.
  - Contents: `ai.py` (the bot), `bots/` (frozen older versions v0–v6 and `fast_rival.py`), `sim/` (a local simulator that drives the official engine), `benchmark.py`, `EXPERIMENTS.md`, a dashboard, and `ranklog.py`/`analyze_ranked.py` for ranked logs.
  - The author states that they found no other v2 bots on GitHub ("de som finnes er for v1") and used no code from others.
  - Sources: [repo](https://github.com/Oskar-Strand/grocerybot), [README](https://github.com/Oskar-Strand/grocerybot/blob/main/README.md), [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)

**Intermediate trucks ruleset (not town)**
- **emilieklaussen/grocerybot.** Python bot plus a Rust part, a simulator and tools. Created 2026-10-28, last commit 2026-11-25, no license file.
  - Its description says "Bot for Grocery Bot-konkurransen, skrevet i Python og Rust, med simulator og planlegging av trekk".
  - It targets the solo Easy–Nightmare stores with trucks. Its NOTES.md is a long paired-test log.
  - Source: [repo](https://github.com/emilieklaussen/grocerybot)
- **aleamu27/grocerybot.** It is now gone: GitHub returns 404 and `git clone` fails. It had no license.
  - Firecrawl's developer index still has its description: "Hierarchical bot for Grocery Bot (NM i AI): tour-auction planner, WHCA*/CBS router, exact local engine and SPRT tooling". — [Firecrawl dev index entry for github.com/aleamu27/grocerybot](https://github.com/aleamu27/grocerybot)
  - Its content survives only as a summary in emilieklaussen's NOTES.md. — [emilieklaussen NOTES.md](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)
- **ingin97/grocerybot-replays.** An HTML archive of 122 replays (Easy–Nightmare, 300/500 rounds) published 2026-10-24 to 2026-11-01, for example Nightmare 696 points with 66 orders. It has no bot code and no license. — [repo](https://github.com/ingin97/grocerybot-replays)

**v1 warm-up (Feb–Mar 2026)**
- **KhalilYusuff/GroceryBot.** A C# bot "for the AINM Grocery Bot challenge … used to participate in NM i AI 2026". It uses WebSocket and role-based bots (courier/active_picker/buffer/reserve, according to its debug traces). Created 2026-03-09, updated 2026-10-20, no license. — [repo](https://github.com/KhalilYusuff/GroceryBot)
- **jsttr05/grocery_bot.** "NM i AI oppvarmings oppgave, grocery bot". Python with A* (`bot_hard.py`, `best_medium.py`), from 2026-03-13, no license. The file contains a hard-coded (now expired) v1 game token. — [repo](https://github.com/jsttr05/grocery_bot)
- Many generic "NM i AI 2026" team monorepos exist from 2026-03-18 to 22, but they cover the main tasks (Tripletex, NorgesGruppen object detection, Astar Island), not Grocery Bot. — [GitHub search "nmiai"](https://github.com/search?q=nmiai&type=repositories)

**Unrelated or empty name matches**
- These share the name only: verzac/grocer-discord-bot (Discord list bot), simongroll/grocerybot (WhatsApp/Amazon Fresh), DriedBaguette/GroceryBot, liakify/grocerybot, Euqinu/grocery-bot, ignatyev/grocerybot-mvp, and GabeSiggy/PickList (only a `.gitignore`). — [GitHub search "grocerybot"](https://github.com/search?q=grocerybot&type=repositories)

**Packages**
- PyPI `grocerybot` and `grocery-bot`, and npm `grocerybot` and `grocery-bot`, all return 404. The official client is installed via `curl -fsSL https://grocerybot.no/install.sh | sh`. — [How to play](https://grocerybot.no/how-to-play)

**Our own repo**
- GitHub reports `MamaG1983/ALI` as `"visibility":"public"`.
- `gh search code "grocerybot.toml"` and `"grocerybot.no"` return files from it: CLAUDE.md, `.github/workflows/grocerybot-ranked.yml`, `grocerybot_v2_town/README.md`, `grocerybot/OFFICIAL_RESULTS_V41.md` and others. Strategy notes are therefore readable by competitors. — [GitHub code search](https://github.com/search?q=grocerybot.toml&type=code)

### Inferences
- The public v2 material is effectively one strong repo. Oskar-Strand's experiment log is the most valuable competitor source, because it uses the same paired-seed methodology our KONTROLL.md requires.
- The aleamu27 repo was probably made private or deleted after the trucks phase. Its ideas are only second-hand.
- Our public repo can be read by competitors, and Oskar-Strand's log shows they analyse rival behaviour from replays (see the rivals section below).

### Gaps
- Gists could not be searched: `gh search` has no gist search, and web search found none. GitLab, Kaggle and Hugging Face searches returned nothing relevant via general web search. No dedicated GitLab API search was run.
- The GitHub API repo endpoint was blocked in this session, so licenses and dates come from `gh search repos` metadata and git logs of shallow clones.
- The engine's source (`github.com/astar-as/grocery-bot`, linked from the site) is described as not public. — [emilieklaussen NOTES.md](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)

## What strategies do they use (order choice, claiming, departure, batching, shop/loading, rivals, endgame)?

### Takeaway
Oskar-Strand (v2) finds that **orders per trip and claiming fast** decide ranked games. Its v6 replaces thresholds with a global greedy insertion: each truck has a plan, valued at expected points minus a price of 6 points per truck-tick. An empty truck that is docked or within 20 ticks of home always takes the best order. A loaded truck leaves when it is full or when no further order pays. Rival-avoidance filters and order hoarding were measured to lose. The trucks-ruleset bots found that the gains come from global item assignment (regret insertion), not from pathfinding.

### Cited Findings
**Oskar-Strand v6 (current ai.py, 2026-12-23)**
- How v6 values and assigns orders:
  - Each truck has a plan, valued as expected points − LAMBDA (6 points per truck-tick) × the time until the truck is home again, plus TRIP_COST.
  - Every tick, orders are assigned greedily over all truck×order pairs together. The algorithm picks the insertion that raises value the most, counting extra road time, delay and lateness for the truck's other orders, and the end of the game.
  - Source: [EXPERIMENTS.md, "v6: ny claim-strategi"](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- An empty truck always takes the best order if it is docked or less than 20 ticks from the shop (`GB_V6_AHEAD=20`). A loaded truck leaves when it is full or when no order is worth adding. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Why the 20-tick rule matters:
  - Without it, returning trucks rarely claimed, then lost the race, 120–140 times per game in Kongsberg. Adding the rule gave **+1 729 ±331** (46/48 pairs) against v6, and empty truck-ticks fell from 184 to 85.
  - v6+R against v4 on seeds 21–28 that were not used for tuning: **+4 429 ±507** (47/48), with average place 2.9 against 8.8, 4.2 orders per trip against 2.3, and 0.7 km per delivery.
  - Source: [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Travel times come from search trees over the road network. A straight-line guess (1.4 × distance at 25 km/h) is used only when the per-tick search budget runs out, in under 0.6 % of lookups. Banning the guess entirely had no effect (−8 ±338). — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Routes are the fastest route by edge speed limits, including waits at signals, crossings and stops, rather than the default shortest-metres route. "Raske ruter" gave +460 ±208 early on. Stop order is 1.7 % from optimal, and batching saves 52 % road time against single deliveries. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)

**Shop and loading (v4, kept in v6)**
- Just-in-time picking: robots start picking for a truck only when it is 14 ticks from parking (`JIT=14`), so they do not stand at the bay holding items. Result: **+170 ±184** over 96 pairs, sign test p = 0.016. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- A stop at the shop is costed as 10 ticks (TRIP_COST), not 1: +524 ±186. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- These picking variants were rejected or neutral:
  - Hungarian matching of items to robots: +8 ±460.
  - Staging finished robots near the bay: −351 ±523.
  - Priority for robots serving the waiting truck: +179 ±435, paused.
  - Pre-picking stock: −419 to −543.
  - Source: [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Measured bottlenecks:
  - A truck waits about 12.5 ticks in the shop per trip.
  - About 9.5 of 20 robots are idle while a truck waits.
  - In a ranked game, 66 % of robot actions were `wait`, and trucks stood 18 % of the time in the shop waiting for items.
  - Source: [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)

**Thresholds and rival handling (earlier versions)**
- V5b set a claim threshold of T = 6.6 points per truck-tick and waited up to 6 ticks.
  - It helped against strong copies (+1 949 ±477 with 7 copies) but hurt against many weak `reference` rivals (−982 ±460 with 4 of them).
  - Against 8 "fast rivals" it was −1 009 ±773 against v4, because of 592 empty truck-ticks.
  - The threshold was later abandoned in favour of the v6 price.
  - Source: [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Rival model: skipping orders a rival is closer to cut lost claims from 4.69 to 0.38 per game but cost **−4 311 ±1 507** (margin 1). With margin 6 it was −930 ±838.
  - The author's reasoning: "Et tapt claim koster bare ca. en runde" (a lost claim costs only about one tick), and having orders to choose from is worth more.
  - Source: [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Avoiding road hubs (betweenness) gave −130 ±199. The engine's traffic is a random per-road field with no queueing at hubs. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Contested claims: when two players claim in the same tick, the truck that can get there fastest wins. The loss appears in the next state's `rejected` list. — [How to play](https://grocerybot.no/how-to-play)

**Endgame and hoarding**
- Claiming 1–3 extra orders and holding them unloaded scored −1 104 to −1 757 (0/6 better). Half the loss came from the −50 end penalty and half from fewer deliveries, because the 5-slot limit filled up. Rivals' scores were unchanged. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Lateness is cheap: 8 ticks late costs −5 percentage points, and lateness cost about 123–150 points per game. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)

**Their ranked analysis (2026-12-22 19:00, Oslo, 9 players; they placed 8th with 16 857 points and 134 deliveries)**
- The winner, "Sand Sjøl", scored 23 378 with 192 deliveries. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Rivals had 4.05–4.82 orders per trip against their 3.19, with a similar number of trips.
- Rivals claim almost at once: median 1 tick after the order appears, 68 % within 1 tick. Their own median was 4.
- The winner's shop was on the outskirts, but it won with short trips (median 29 ticks) and trucks at home 42 % of the time.
- They also observed that **"MamaG fikk trukket ca. 9 ordrer à 50 ved slutten, Optimus Claudius 6 og Jonelix 5. Vinneren hadde 0"**. That means our bot paid about 9 × 50 in end penalties in that game.
- Order supply: 1 567 new orders per Oslo game with 9 players. They deliver about 11 %, roughly their share of capacity. When they try for a near order (< 13 ticks from their shop) they win 83 % of the time. Their open idea is a reserve truck that waits for near orders. — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)

**Trucks-ruleset bots (emilieklaussen; aleamu27 via emilieklaussen)**
- Regret-insertion item assignment, after Chen et al., RA-L 2021 (arXiv:2110.14891), with an LNS budget of 0.15 s per round.
  - Gains were +18 to +81 per store on held-out seeds.
  - The author's lesson: "a global assignment that minimises truck completion time beats per-bot greedy jobs by a wide margin".
  - Source: [emilieklaussen NOTES.md](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)
- Pathfinding ideas failed: PIBT failed (Nightmare 24 against about 540), and hand-designed guidance lanes hurt. Randomized priority orders in the router helped (+23.8 ±11.1, +20.3 ±11.5). Central parking for idle bots gave Expert +28.8 ±8.2. Anticipatory stocking and backup carriers hurt, because extra moving bots add congestion. — [emilieklaussen NOTES.md](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)
- aleamu27, as summarized by emilieklaussen:
  - A tour auction over all tours of up to 3 items, with 1.25× hysteresis.
  - A WHCA* plus local CBS router.
  - A guidance graph tuned with CMA-ES (Nightmare +33).
  - A rollout planner on Easy (+20) and Medium (+16), and central parking (+16).
  - Reported starter→v5 means: 144→153, 161→211, 150→241, 118→256, 208→590.
  - Source: [emilieklaussen NOTES.md](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)

### Inferences
- Oskar-Strand's v2 findings line up with our KONTROLL.md: lost contested orders are cheap, the game is limited by order supply, and aggressive copies lose. Their newest result also points the other way: claim immediately and fill trucks to about 4 orders per trip, priced per truck-tick rather than gated by a threshold.
- Their observation that our bot took about 9 × −50 penalties in one ranked game is a concrete, checkable lead for our endgame logic. It is a single game, though, so it may be noise.
- The trucks-ruleset lessons transfer only partly to v2. Shop-floor movement is the same as v1, but v2 is bounded more by truck trips than by robot coordination: Oskar-Strand reports that robots are mostly idle.

### Gaps
- I did not run or verify Oskar-Strand's numbers. Their simulator rivals are their own frozen copies plus "fast rivals" calibrated to one ranked log, so the figures are self-reported.
- I found nothing about how the current v2 top players handle the endgame: whether they stop claiming near tick 600, or unassign before the end.

## Are there public write-ups from top-ranked players (Klaud, Mossberg, "holy slop", "august indal", Rustam, "Black Table", drivez, elliotggarcia)?

### Takeaway
None found. A web search combining those names with grocerybot returned zero results. The only player names in public material are "Sand Sjøl" (a ranked winner), "Optimus Claudius" and "Jonelix", all mentioned in passing in Oskar-Strand's log.

### Cited Findings
- The query `grocerybot ranked Klaud OR Mossberg OR "holy slop" OR "Black Table" OR drivez OR Rustam` returned 0 web results (Firecrawl search, 2026-12-25).
- Player names that do appear: "Sand Sjøl", "Optimus Claudius", "Jonelix" and our "MamaG". — [Oskar-Strand EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- Organizer posts on LinkedIn:
  - Over 200 bots built. — [Norwegian AI Championship post](https://www.linkedin.com/posts/norwegian-ai-championship_more-than-200-of-you-have-built-a-bot-in-activity-7521560077984550912-yFMj)
  - 447 teams played before NM i AI 2026. — [NorgesGruppen Data launch post](https://no.linkedin.com/posts/norgesgruppen-data_grocery-bot-launch-activity-7513999199093538816-cWLG)
  - Three seasons lead up to NM i AI 2027. — [NorgesGruppen Data post](https://no.linkedin.com/posts/norgesgruppen-data_nmiai-grocerybot-kunstigintelligens-activity-7533489715937718272-Pctp)
  - None of these posts are competitor write-ups. The last one could not be scraped beyond its snippet.
- The uggi.no recap of NM i AI 2026 has no Grocery Bot techniques, only the general lesson "simple + strong beats complex + weak". — [emilieklaussen NOTES.md, citing uggi.no/blog/nm-i-ai-2026](https://github.com/emilieklaussen/grocerybot/blob/main/NOTES.md)

### Inferences
- Top v2 players appear to keep their code and strategy private. Rival behaviour can only be inferred from replays and from the visible positions of rival trucks.

### Gaps
- I did not search LinkedIn, Reddit or Discord with each name individually. LinkedIn pages cannot be scraped with these tools.

## Is there a published ReferenceBot or starter kit, and what does it do?

### Takeaway
Yes. `grocerybot init` creates a deliberately weak starter (`ai.py`). The installed client also ships a built-in `reference` AI and a `starter` AI, which can be used as practice opponents or benchmark baselines. Neither has published source, but their behaviour is described in the official protocol.

### Cited Findings
- `grocerybot init my-bot` creates `ai.py`, "a starter that plays badly on purpose", plus the full protocol. `grocerybot practice` and `grocerybot benchmark --seeds … --save/--compare` measure changes. — [How to play](https://grocerybot.no/how-to-play)
- The starter uses one truck and one robot, takes the oldest open order, carries one order per trip and uses default routes. — [BOT_PROTOCOL.md (copy in Oskar-Strand repo)](https://github.com/Oskar-Strand/grocerybot/blob/main/BOT_PROTOCOL.md)
- The built-in reference AI uses "all robots and trucks, small batches, fastest routes". It "beats the starter by 2–10× in full-fleet matches and is still late on most orders". It is selectable with `--opponent reference` or `--baseline reference`. — [BOT_PROTOCOL.md](https://github.com/Oskar-Strand/grocerybot/blob/main/BOT_PROTOCOL.md)
- Reference bots use `engine.observe`, the player-visible projection, rather than internal state. There is no automatic fallback to the reference AI for an external player who disconnects. — [BOT_PROTOCOL.md](https://github.com/Oskar-Strand/grocerybot/blob/main/BOT_PROTOCOL.md)
- Reference strength: about 9 114 points against v4's 24 183 in a 3-player lobby. With 7 reference rivals, v4 scored 25–28k and 430–490 orders expired unused. The author therefore calls reference rivals "for snilt" (too soft). — [EXPERIMENTS.md](https://github.com/Oskar-Strand/grocerybot/blob/main/EXPERIMENTS.md)
- A v1 bot can run in v2 practice: "Your v1 bot runs the store and a built-in driver handles the trucks", but not in ranked. — [How to play](https://grocerybot.no/how-to-play)

### Inferences
- Testing only against the engine's reference bots overstates performance badly. Oskar-Strand's "fast rival" (claims immediately, including on the way home, and tops up with near orders) is a better-calibrated opponent model, tuned to match ranked statistics.

### Gaps
- The source code of the reference and starter AIs is only inside the installed client. I did not inspect it here.

Queries tried:
- GitHub repos: "grocerybot", "grocery-bot", "grocery_bot", "nmiai grocery", "ainm grocery", "nm-i-ai", "nmiai", "grocerybot v2", "grocerybot-v2", "grocery bot NM".
- GitHub code: "grocerybot.toml", "grocerybot.no", "grocerybot" match_start, "grocerybot install.sh".
- Web: "grocerybot.no", "grocerybot" github bot (developer index), "grocery bot" competition ranked trucks orders, "grocery bot" NM i AI blog strategi, the competitor names + grocerybot, and grocerybot.no trucks claim orders linkedin/medium/dev.to/reddit.
- Registries: PyPI and npm for "grocerybot" and "grocery-bot".
