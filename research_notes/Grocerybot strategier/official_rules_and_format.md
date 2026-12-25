# Grocery Bot v2 (grocerybot.no): official rules, mechanics, towns, ranked format and public info

Research date: 2026-12-25 (UTC). Engine version stated publicly: `grocerybot-v2.11`, protocol `grocerybot.v2`, CLI `0.1.0+58ced8f65bec`.

**Source legend**
- [HTP] = https://grocerybot.no/how-to-play. Official, public without login.
- [PROTO] = https://grocerybot.no/BOT_PROTOCOL.md. Official full protocol, public. `grocerybot docs` prints the same file.
- [CLI] = the official CLI bundle, downloaded from https://grocerybot.no/grocerybot.pyz through https://grocerybot.no/install.sh (sha256 974111…719d). It contains the engine source (`engine/rules.py`, `engine/simulation.py`) and every town's `public/data/towns/<id>/town.json`. These are primary sources: the code the organisers ship to players. My readings of the code are marked "(code)".
- Other sources (blogs, LinkedIn) are cited inline. Anything marked **Inference** is mine and not stated by the organisers.

---

## 1. What do the official rules say about the mechanics?

### Takeaway
The official docs are detailed and public. Each player runs 5 trucks and 20 shop robots for 600 ticks against a shared order board. Points come only from delivered orders: 100 + 20/km, minus 5% for every full 8 ticks late, +20% in rush hour. Every claimed order still undelivered at the end costs −50. Two key facts are easy to miss:
- A contested claim goes to the truck with the shortest current traffic-aware travel time to the customer, measured from where that truck is now (code).
- Since v2.11 the order supply scales with the number of trucks, so choosing which orders to take matters more than racing for them.

### Cited Findings
**Format and fleet**
- Each player has 5 trucks and 20 shop robots. A match is 600 ticks at 1 tick/s (~10 minutes). Each tick is 20 game seconds, and every shop robot may act twice per tick — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)
- The time-of-day clock runs 06:00–23:00, at 102 clock seconds per tick in a full match — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Matches are deterministic: "The same map, seed and actions always give the same game." — [HTP](https://grocerybot.no/how-to-play)
- There is no human in the loop. The bot runs on the player's own computer, and the server receives only JSON actions — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**The shared order board and claiming**
- All players in a lobby share one order list and compete for the same orders — [HTP](https://grocerybot.no/how-to-play)
- `claim` works only while the truck is docked or returning. A truck can hold at most 5 active claims, counting its cargo — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Same-tick contested claims: "shortest current traffic-aware travel time, then a seed-derived tie-break. Arrival order of messages does not decide." The losing claim still gets `accepted`, then shows up in the next state's `rejected` list as "Contested claim won by another action" — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md). HTP puts it more simply: "the truck that can get there fastest wins it" — [HTP](https://grocerybot.no/how-to-play)
- (code) The travel time is measured from the truck's current anchor, which is its current node or the end of the edge it is on, plus the time left on that edge. It goes to the order's customer node, using the traffic factor, rush hour and closures of the current tick (`_claim_time` in `engine/simulation.py`). Ties are broken by a hash of (seed, tick, order, player, truck). All claims are resolved before any other truck action. Orders are processed in sorted order-ID order — [CLI](https://grocerybot.no/install.sh)
- The order is yours only if the next state shows it with `status: "claimed"` and `by` equal to `you` — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- `unassign` returns an order before any items are loaded. It costs 5 points, and the order's original deadline stays fixed — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Order supply (v2.11 change)**
- At the start, `max(8, 2 × trucks) × players` orders are open, which is 10 per player. After that, 0.055 new orders arrive per truck in the match per tick, released every 3 ticks. That is about 2.5 orders/tick with 9 players (45 trucks) and 1.4 with 5. Unclaimed open orders expire after 45 ticks — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)
- On the v2.11 change, the docs say: before it, "every 3 ticks released `max(1, ceil(players × trucks / 12))` orders, which starved big lobbies (1.33 a tick for 45 trucks) and turned most orders into claim races. Expect more open orders, fewer contested claims and some orders expiring, so choosing which orders to take matters more." — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Orders are released on a seeded schedule that does not depend on claims. Each order needs 4–7 items from 21 product types — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Shop, picking and loading**
- Each robot carries 3 items and picks from an adjacent shelf. Walls, shelves and other robots block movement. Stock is unlimited — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Robots resolve in two rounds: every bot's first action in ID order, then every bot's second action. The spawn cell allows stacking — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Since v2.10 the bays are spread along the top wall at x = 2, 7, 11, 16 and 20 (y = 0), with load cells at x−1, x and x+1 on row y = 1. The docs say to read `bays` and `load_cells` from `match_start` rather than hard-coding them — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Loading time: once an order is fully picked, it takes 30 game seconds of bay loading per order, and orders load in parallel. Loading itself scores nothing. A load finished in a tick cannot be dispatched in that same tick — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)
- Shop interiors are independent but identical for every player — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Trucks and routing**
- `dispatch` sends 1–5 fully loaded orders, with `ready_at_tick <= tick`, in the stop order you choose. Partial batches are allowed. Trucks never leave on their own — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Without a `route`, a truck takes the shortest path in metres and ignores speed limits, traffic, rush hour, lights and STOP signs. Realistic truck speed is the limit ÷ car calibration ÷ 1.15, capped at 80 km/h. Traffic multiplies speed by 0.45–1. The docs advise sending `route` after dispatch and again for the way home — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- `return` sends the truck home. Undelivered cargo goes back to the queue with its original claim, loaded items and deadline. After each delivery the truck waits 10 game seconds — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Resolution order within a tick: validate batches → resolve all claims → each player's other truck actions → shop bots in ID order → move trucks → advance the clock, events and order stream — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Rivals' truck positions and statuses are public. Their cargo, claims, routes and shop inventories are private — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Scoring, deadlines and penalties**
- Base reward is `100 + floor(20 × shortest road km from the closest shop)`. "Closest shop" means the nearest of any player's shops, not your own. `direct_seconds` is the minimum free-flow time across all shops — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play) ("from the nearest player's store")
- `deadline_tick` is null until the first claim. It is then fixed at `released_tick + 8 + 30 + 3 × item_count + drive allowance`. The drive allowance is the road distance from the **first claimer's** shop at `allowance_kmh`, which is set per town (0.8 × the town's calibrated median truck speed), rounded up to 20-second ticks. The docs warn: "Delaying a claim leaves less time to deliver." — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Lateness: each full 8 ticks late takes 5 percentage points off both the reward multiplier and customer satisfaction, down to 0. The points are floored, then `floor(adjusted × 0.20)` is added if the delivery completes in rush hour — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Rush hours are 07:00–09:00 and 15:00–17:00, with the end of each window excluded. Traffic is slower then, and deliveries earn +20% — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- At match end, each claimed but undelivered order costs −50. The total score can be negative — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Placement goes by score first, then deliveries. Equal score and equal deliveries share a placement — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Timing and protocol limits**
- Reply window `response_ms` is 750–1000 ms and must be read every tick. A late reply means the bot does nothing that tick, unless an earlier `plan` covers it. A reply may queue up to 10 ticks of plans, and any new reply replaces the whole queue — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)
- Limits: up to 80 actions per tick (2 per robot + 8 per truck), 10 messages/s, and 262,144 characters per message — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- In ranked, `seed` is always sent as 0, and every ranked lobby has its own real seed. Ranked starts have no countdown, so initialisation must fit inside the response window. Local practice gives 5 extra seconds at tick 0 — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- If a bot disconnects, the simulation keeps running: its robots wait and dispatched trucks keep driving. There is no fallback AI — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Difficulty and traffic**
- There are five difficulties, and they change only the traffic. Ranked is always `medium` — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- (code) Medium traffic means 4 jammed and 12 slow edges, or 10 jammed and 22 slow in rush hour. Jam speed is 0.45, and the traffic field refreshes every 20 ticks (`TRAFFIC` in `engine/rules.py`). In Kongsberg the rush speed multiplier is 0.78; towns override it (see section 2) — [CLI](https://grocerybot.no/install.sh); refresh intervals and multipliers also in [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

**Organisers' own strategy hints** ("The server's defaults are naive"), roughly in order of gain — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
1. Use every truck and every robot.
2. Choose orders by value per minute and by deadline, not by age. Skip orders you cannot deliver on time. Claim near your own shop.
3. Batch up to 5 orders per truck, with nearby customers together. Try all 120 stop permutations using real drive times and deadlines.
4. Use fast routes out and home. Re-plan when traffic changes, at rush-hour boundaries and around closures.
5. Split picking across robots, avoid robot jams, pre-pick for the next trip, and claim while trucks are returning.
6. Rush hour (+20%) changes the trade-offs. Expected times are fixed at claim, so claim early.

They also say the built-in `reference` AI beats the starter by 2–10× "and is still late on most orders: the ceiling is far higher."

### Inferences
- Contested claims favour whoever has a truck physically close to the customer right now. That includes a truck on its way home, because claiming while returning is allowed. A rival returning through your area can out-claim your docked truck.
- The deadline is fixed by the first claimer's shop distance, so a player who wins an order with a returning truck may have a generous or a tight deadline, depending on where their own shop is.
- With −50 per undelivered order and expiry after 45 ticks for unclaimed orders, over-claiming near the end of the match is the main way to lose points. Losing a contested claim costs nothing beyond the lost opportunity. This is consistent with the team's KONTROLL finding that "lost contested orders cost almost nothing".
- Clock arithmetic (my calculation from 102 clock seconds per tick, starting at 06:00): rush hours fall at about ticks 35–106 and 318–388.

### Gaps
- No public changelog page exists (`/changelog` redirects to login). Version changes (v2.10 bays, v2.11 supply) are documented only inside BOT_PROTOCOL.md.
- The exact customer-location distribution and "homes-per-area weighting" are not documented. The docs say this "awaits a richer offline map build".

---

## 2. What towns/maps exist and how do they differ?

### Takeaway
There are seven ranked qualifier towns: Bergen, Bodø, Grimstad, Molde, Oslo, Tromsø and Trondheim. Kongsberg is the offline default and is not ranked. All share the same clock, rush hours, fleet and rules. They differ in road network, seat count, calibrated truck speed, drive allowance, medium rush-hour slowdown and the road that closes in the mid-game accident. On medium, Oslo and Tromsø have **no** rush-hour speed penalty (rush_speed = 1.0).

### Cited Findings
- Ranked lobbies are played in a town drawn at random from the NM i AI qualifier towns (Bergen, Bodø, Grimstad, Molde, Oslo, Tromsø, Trondheim). Each player gets a different shop location, "picked so that every shop has about the same access to customers". Grimstad and Molde take at most 5 players — [HTP](https://grocerybot.no/how-to-play)
- Shop sites are a balanced spawn layout (`balanced-spawns-v1`), placed on roads and not at real stores. A lobby of N players uses the first N sites of `fill_order`, and the match seed decides who gets which site — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- `map.town` carries the town's `incident` (road closure), `calibration` and `rush_hours`. The docs tell bots to read the map, speeds and rush hours from the messages and never assume Kongsberg — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Town parameters from the official `town.json` files in the CLI bundle — [CLI](https://grocerybot.no/install.sh):

| Town | Seats (min–max) | car_calibration | allowance_kmh | medium rush_speed | Max customers | Incident road |
|---|---|---|---|---|---|---|
| Bergen | 3–10 | 1.34 | 17 | 0.94 | 90 | Puddefjordsbroen |
| Bodø | 3–9 | 1.24 | 18.5 | 0.84 | 83 | Sjøgata roundabout |
| Grimstad | 3–5 | 1.26 | 18.5 | 0.86 | 85 | Storgaten bridge over E18 |
| Molde | 3–5 | 1.28 | 19 | 0.91 | 90 | Langmyrvegen |
| Oslo | 3–10 | 1.27 | 19 | 1.00 | 90 | Hausmanns bru |
| Tromsø | 3–10 | 1.32 | 20 | 1.00 | 90 | Kirkegårdsvegen |
| Trondheim | 3–9 | 1.29 | 18 | 0.95 | 90 | Elgeseter bru |
| Kongsberg (not ranked) | 1–10 | 1.28 | 20 | 0.78 | 90 | Kongsberg bru |

- Measured median fastest-route speeds: Bergen 18.3 km/h (10.7 in rush), Bodø 21.0 (12.0), Grimstad 21.2 (12.2), Molde 23.2 (13.2), Oslo 20.3 (12.1), Tromsø 18.8 (10.7), Trondheim 19.4 (11.4) — `calibration_notes` in [CLI](https://grocerybot.no/install.sh) town.json files
- The organisers rebalanced towns on 2026-11-27 by changing allowance_kmh, using reference-AI-in-every-seat runs on medium (seeds 1–8). Targets were an on-time rate of about 58–63% at full seats (51–55% at 5 seats). The changes: Tromsø 17→20, Molde 22→19, Grimstad 20→18.5, Bodø 19→18.5 — `calibration_notes` in [CLI](https://grocerybot.no/install.sh)
- (code) Incident timing: the accident closure starts at tick `max(12, ticks//3 + hash(seed) % (ticks//10))`, which is ticks 200–259 in a 600-tick match. It lasts `min(360 / 20, ticks/5)` = 18 ticks. Future events are not exposed, so bots learn of it only when it is active — [CLI](https://grocerybot.no/install.sh) (`engine/simulation.py`); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md) ("Future events are not exposed")
- Town maps other than Kongsberg's download once on first use of `--town ID` into `~/.cache/grocerybot/towns` — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)

### Inferences
- On medium in Oslo and Tromsø, rush hour gives +20% points with no rush speed penalty from the town multiplier. (Rush-hour jam and slow edges from the medium traffic profile presumably still apply.) This makes rush-hour deliveries in those two towns especially valuable. The interaction of town rush_speed with the global TRAFFIC table is my reading of the code and is not documented.
- Seat count matters: Grimstad and Molde lobbies have at most 5 players, so supply is about 1.4 orders/tick and there are fewer rivals. The relative value of order selection versus claim racing differs from 9–10-seat towns.
- In 9–10-seat towns (Bergen, Oslo, Tromsø, with Bodø and Trondheim at 9), "waves of ~9 bots" fits the town seat caps combined with the 10-player lobby maximum.

### Gaps
- Per-town customer count and spatial distribution were not extracted. Only `max_customers` (83–90) is listed.
- I found no public statement on how often each town is drawn (the docs say only "at random").

---

## 3. How does ranked work?

### Takeaway
Ranked slots run daily at 15:00 and 19:00 Europe/Oslo, and check-in opens 15 minutes before. Checked-in bots are split into lobbies by conservative OpenSkill rating, with a maximum of 10 per lobby per the 20 Nov settings. All lobbies in a slot share a seed and play one medium match. Rating moves by placement within the lobby. Ratings are kept per season, and Season 1 started around 1 December 2026.

### Cited Findings
- Regular ranked games start at 15:00 and 19:00 Norwegian time, and organisers can schedule extra slots. Every ranked game counts toward rating — [HTP](https://grocerybot.no/how-to-play)
- Check-in opens 15 minutes before the start. The bot must keep running until the game ends. "If your bot is checked in when the game starts, you play." Each account may check in once per slot. The CLI waits if check-in opens within 60 minutes; otherwise it prints the next start time and exits. Disconnecting before the slot removes your check-in — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Close codes 1001, 1012 and 1013 mean "come back", and the CLI re-checks in for up to 2 minutes. Other close codes are final. With `&redirect=1`, the server may move the socket to another game server — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Allocation: "accounts are assigned to lobbies using their conservative rating". All lobbies share a seed and difficulty (medium) and play one full-length match. The live settings on 20 November 2026 were 2 check-ins required to start a slot and 10 players maximum per lobby. Current values (`minLobby`, `maxLobby`, `checkinMinutes`, `minMatches`) are at `GET /api/ranked`, which needs sign-in — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- If too few bots check in, the slot is cancelled without rating changes — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)
- Rating: everyone starts at 1000, and the rating is OpenSkill. Placement inside the lobby moves it: "beat higher-rated bots and you climb more." The displayed rating is `round(1000 + 40 × (mu − 3σ))` — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- The first 5 ranked games in a season are hidden placement games. The live prize eligibility threshold is 5 rated matches — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Ranks: Bag <1000, Basket 1000–1099, Cart 1100–1199, Forklift 1200–1299, Truck 1300–1399, Road Train 1400+. Warehouse is the top 10 among Road Train players. API tier IDs go up to `grossist` (1500+) — [HTP](https://grocerybot.no/how-to-play); [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- Seasons: "Ratings are kept per season, and every season starts fresh at 1000. Games before the first season are pre-season free play." — [HTP](https://grocerybot.no/how-to-play). The home page shows "Season 1" — [grocerybot.no](https://grocerybot.no/)
- A LinkedIn post by NorgesGruppen's KI-lab lead, dated 2026-12-01, announces Grocery Bot v2. The search snippet reads "Season 1 of Grocery Bot v2 starts today" — [LinkedIn](https://no.linkedin.com/posts/tomsivertsen_grocery-bot-v2-klarer-boten-din-%C3%A5-h%C3%A5ndtere-activity-7533534049559142400-5WtV)
- Ranked replays are not available to players. A player can watch their own shop live, and signed-in viewers can watch any shop floor during a game — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md); [HTP](https://grocerybot.no/how-to-play)

### Inferences
- Lobbies are formed by conservative rating (mu − 3σ). New or uncertain accounts are therefore seeded low, and a strong new bot first meets weaker lobbies. OpenSkill gains are then modest, because those opponents are rated lower.
- Every lobby in a slot shares one seed. This suggests lobbies within a slot see the same order stream and traffic, though they may be in different towns. The docs say a town is drawn per lobby, so whether the town is shared is unclear.

### Gaps
- Season length and end date are not stated publicly.
- The exact OpenSkill model variant and its parameters (beta, tau) are not published.
- Whether the town is drawn per slot or per lobby: HTP says "Each lobby plays one game in a town drawn at random". I found no confirmation of whether lobbies in the same slot can get different towns.

---

## 4. Public pages, FAQs, blogs, news and organiser statements

### Takeaway
Grocery Bot is an NM i AI (Norwegian AI Championship) challenge, built under the GitHub org `astar-as` (Astar) and supported by NorgesGruppen/MENY. v2 Season 1 adds cash prizes, MENY gift cards and a ticket to a physical final spot at NM i AI 2027. Public strategy writing so far concerns v1.

### Cited Findings
- Public without login are `/`, `/how-to-play`, `/privacy`, `/BOT_PROTOCOL.md` and `/install.sh`. HTP itself says: "The lobby, leaderboard, stats, practice room, player pages and replays need you to log in. Only this page, the front page and the privacy page are open." — [HTP](https://grocerybot.no/how-to-play)
- My own probes on 2026-12-25: `/docs` → 307 redirect to `/how-to-play`. `/rules`, `/faq`, `/changelog`, `/stats` and `/leaderboard` → 302 to login (auth.ainm.no). There is no public FAQ or changelog page — direct requests to [grocerybot.no](https://grocerybot.no/)
- The source link on HTP (`github.com/astar-as/grocery-bot`) returns 404 when not logged in, so the repo is private or restricted — [GitHub](https://github.com/astar-as/grocery-bot)
- "Grocery Bot is an NM i AI challenge. Map data from OpenStreetMap contributors." The home page reads "Supported by MENY" — [HTP](https://grocerybot.no/how-to-play); [grocerybot.no](https://grocerybot.no/)
- Prizes (v2): "Nå med pengepremier, MENY-gavekort og billett til fysisk finaleplass på NM i AI neste år!" (now with cash prizes, MENY gift cards and a ticket to a physical final spot at NM i AI next year) — [LinkedIn, 2026-12-01](https://no.linkedin.com/posts/tomsivertsen_grocery-bot-v2-klarer-boten-din-%C3%A5-h%C3%A5ndtere-activity-7533534049559142400-5WtV). Exact amounts were not found.
- NM i AI 2027 holds regional events in Tromsø (9 Feb), Bodø (12 Feb), Trondheim (15 Feb), Molde (18 Feb), Bergen (22 Feb), Grimstad (1 Mar) and Oslo (4 Mar). The final is at NBIM, Oslo, 11–12 March 2027 ("Dates may change"). These match the seven qualifier towns — [ainm.no](https://ainm.no/)
- History: before NM i AI 2026, 447 teams played 89,342 rounds of the warm-up. Grocery Bot returned on grocerybot.no in October 2026, and that was v1 with docking trucks — [NorgesGruppen Data LinkedIn, 2026-10-08](https://no.linkedin.com/posts/norgesgruppen-data_grocery-bot-launch-activity-7513999199093538816-cWLG); [NorgesGruppen LinkedIn, 2026-10-09](https://no.linkedin.com/posts/norgesgruppen-asa_grocery-bot-launch-activity-7514239619534819328-MSMp)
- v1 (Oct–26 Nov 2026) used different rules: 5 fixed stores (Easy–Nightmare), 300 rounds, 1 point per item and +5 per order, and a best-of score per store. It ended on 26 Nov with 283 players, and the winner's total was 2365 — [uggi.no blog](https://www.uggi.no/blog/grocery-bot-from-42-to-top-15)
- Robot picking rules carried over from v1 to v2. The v2 docs say: "Robots pick items under the same rules as in v1… What's new is that the groceries now have to be driven home." — [HTP](https://grocerybot.no/how-to-play)

**Public strategy and method writing (v1, but the method transfers)**
- [uggi.no blog](https://www.uggi.no/blog/grocery-bot-from-42-to-top-15) (v1, #24 of 283):
  - build a deterministic local simulator first;
  - use paired sequential tests (SPRT) on fresh seeds;
  - pre-register experiments;
  - structural changes (a trip planner, space-time planning) beat parameter tuning;
  - "putting restrictions on how the robots move never paid off";
  - beware the winner's curse: the best of about 20 variants measured +1.5 to +1.7, but only +0.2 on independent confirmation;
  - play one real game early, because the online path differs from dry runs.
- A v1 4th-place finisher's LinkedIn post (2026-12-03) describes a bottom-up, agent-orchestrated development process. It gives no concrete game tactics — [LinkedIn](https://no.linkedin.com/posts/kjetil-haartveit_endte-opp-p%C3%A5-4-plass-i-grocerybotno-v1-activity-7534157265692602368-JMrn)

### Inferences
- The organisers' own hint list in BOT_PROTOCOL.md is the only official strategy guidance for v2. No public v2 write-ups from top players turned up, which is expected while Season 1 is live and prizes are at stake.

### Gaps
- No Reddit or Hacker News threads were found. I ran no Discord search: NM i AI has a Discord linked from ainm.no, but it needs sign-in.
- Prize amounts, number of prize places and the season end date are not public, as far as I could find.
- The uggi follow-up "grocery-bot-v1-under-the-hood" was not read. It covers v1 only.

---

## 5. Public leaderboard, and what do top bots do?

### Takeaway
The v2 leaderboard needs NM i AI sign-in, so there is no public view of ratings or of what top bots do. Search-engine snippets show only fragments of the leaderboard's text.

### Cited Findings
- `https://grocerybot.no/leaderboard` redirects to "Sign in to NM i AI" (auth.ainm.no; Google, GitHub or LinkedIn login) — direct fetch of [grocerybot.no/leaderboard](https://grocerybot.no/leaderboard)
- A search snippet of the staging leaderboard reads: "A grey number has fewer than 10 ranked games behind it. Missing games count as zero." — [staging.grocerybot.no/leaderboard](https://staging.grocerybot.no/leaderboard) (snippet only; this is staging, possibly outdated, and conflicts with the official placement threshold of 5 games)
- After ranked matches, the lobby and leaderboard show placements, scores and rating changes, all behind login — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md)
- The only public benchmark of bot quality is the organisers' statement that the `reference` AI ("all robots and trucks, small batches, fastest routes") beats the starter by 2–10× and is still late on most orders — [PROTO](https://grocerybot.no/BOT_PROTOCOL.md). Town balancing used reference-AI-in-every-seat, giving on-time rates of about 58–63% — [CLI](https://grocerybot.no/install.sh)

### Inferences
- A bot that delivers well over about 60% of its orders on time beats the reference baseline. That is the only public calibration point available.

### Gaps
- No public information was found on what top v2 bots do, or on current top ratings. Answering this would need signed-in leaderboard and lobby access, which was not attempted per the constraints.
