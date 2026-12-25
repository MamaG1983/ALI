# Strategies from analogous competitions and research literature for a competitive multi-truck order-claiming game

Scope note: this covers about 15 search/fetch calls. The primary sources read in full were two Halite III post-mortems (TheDuck314, 6th; aidenbenner, 7th), the Codeforces Hash Code 2018 thread, the DiDi dispatching paper (first 12 pages), and the Branke et al. waiting-strategy paper (excerpt). Several other sources (Ulmer et al., Bryan & Gans, Lux AI, the Meituan paper) were seen only as abstracts or search snippets, and are marked as such below.

Game assumptions used for the comparisons:
- About 9 bots compete.
- A claim is contested in one tick and goes to the fastest truck.
- Rivals claim 92–97% of orders in the tick the orders are released.
- Supply of orders is the binding constraint.
- A truck carries several orders per trip and must load at the shop.

## Q1. Dynamic vehicle routing and dispatch (DVRP, meal delivery, ride-hailing): immediate vs. batched assignment, rolling-horizon insertion, waiting, and repositioning

### Takeaway
Monopoly platforms gain from three things: short batch windows with assignment optimization instead of nearest-vehicle greedy dispatch, postponing commitment, and anticipatory positioning or waiting. All three assume that delaying a decision does not lose the request to a rival. In this game a claim is decided in the release tick, so delay is only safe for orders no rival can reach first. Waiting and positioning ideas transfer better to *where idle or loading trucks are* than to *when to claim*.

### Cited Findings

**Batch windows vs. immediate nearest-vehicle dispatch**
- At DiDi, orders and drivers are gathered over a dispatch window Δt ("typically a few seconds"). The batch is then solved as a linear assignment with the Kuhn–Munkres algorithm. "Compared to the nearest-driver matching strategy, combinatorial optimization with batch windows is able to produce a more optimal dispatching policy in terms of pickup distance." — [Tang/Qin et al., Ride-hailing Order Dispatching at DiDi via RL (Wagner Prize paper)](https://mktal.github.io/pdfs/rl_dispatching_wagner-full-rev4.pdf)
- DiDi then adds long-term value. Each order–driver edge is weighted by the *advantage*, meaning the change in a learned spatiotemporal state value V(location, time) if that driver takes that order. The resulting policy is "collective greedy" with respect to future driver positions. Because the value function is learned offline, "the complexity of online serving remains the same as in the case of the myopic distance-based greedy method." — [same source](https://mktal.github.io/pdfs/rl_dispatching_wagner-full-rev4.pdf)
- DiDi also predicts "the optimal matching moment … rather than dispatching them immediately". In other words, it learns when to delay. — [arXiv 2408.10479, End-to-End RL for Micro-View Order-Dispatching](https://arxiv.org/html/2408.10479v1)
- The literature on batched matching treats the matching interval and matching radius as tunable parameters. — [Gao et al. 2025, Optimizing matching radius for ride-hailing](https://www.sciencedirect.com/science/article/pii/S0360835225004425); [Zheng et al. VLDB 2018, Order dispatch in price-aware ridesharing](http://www.vldb.org/pvldb/vol11/p853-zheng.pdf)

**Waiting strategies**
- Branke, Middendorf, Noeth & Dessouky (Transportation Science) study the case where one extra customer arrives at an unknown location while vehicles are on tour. For **a single vehicle, not waiting is provably optimal**. With **several vehicles, waiting at suitable locations can raise the probability of serving the new customer and cut the average detour**. Finding the optimal waiting schedule is NP-hard. When many new customers arrive, "waiting is unlikely to be of any benefit". — [Branke et al., Waiting Strategies for Dynamic Vehicle Routing (PDF)](https://d-nb.info/1246015668/34); [INFORMS page](https://pubsonline.informs.org/doi/10.1287/trsc.1040.0095)

**Repositioning idle vehicles**
- Branke et al. summarize Bertsimas & van Ryzin (1993): under light traffic, the best place for an idle vehicle is the point that **minimizes expected distance to the next arriving customer**. — [Branke et al. PDF](https://d-nb.info/1246015668/34)
- Thomas & White (2004) and Thomas (2007) study anticipatory route selection and waiting at known potential customer locations. — cited in [Ritzinger, Puchinger & Hartl, survey on dynamic and stochastic VRP](https://inria.hal.science/hal-01224562/document)
- Waiting strategies "design route plans passing through various geographic zones, implicitly considering service … to future requests". — [Ulmer et al. 2020, On modeling stochastic dynamic vehicle routing problems](https://www.sciencedirect.com/science/article/pii/S219243762030008X)

**Anticipation vs. reactive reoptimization**
- Ulmer (2019, Networks) compares reactive route reoptimization with anticipation for stochastic requests. I read only the title and abstract snippet, not the results. — [Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1002/net.21861)

**Postponement and bundling in meal delivery**
- In the Restaurant Meal Delivery Problem (Ulmer, Thomas, Campbell & Woyak, Transportation Science 2021), the best policy combines **postponing assignment decisions** with a **cost-function approximation based on time buffers**. The snippet reports that the best dynamic policies "cut the average cost of an a priori policy by 9.1%". This comes from a search snippet; I did not verify it against the paper. — [ResearchGate](https://www.researchgate.net/publication/320356850_The_Restaurant_Meal_Delivery_Problem_Dynamic_Pickup_and_Delivery_with_Deadlines_and_Random_Ready_Times); [Semantic Scholar](https://www.semanticscholar.org/paper/The-Restaurant-Meal-Delivery-Problem%3A-Dynamic-and-Ulmer-Thomas/d5d589e0046574044ecf61b9e550d7ceff5c96da)
- At assignment, Meituan compares couriers within range using their **current locations and existing orders** to estimate delivery times and delays to already-assigned orders. This is insertion-cost-based assignment. — [arXiv 2612.15284, Urgency-Aware Order Assignment for On-Demand Meal Delivery](https://arxiv.org/html/2612.15284)

**Classification**
- The DVRP taxonomy (Psaraftis, Wen & Kontovas 2016) lists waiting at suitable locations as a standard anticipatory lever. — [DTU Orbit PDF](https://orbit.dtu.dk/files/127119842/DVRP_Taxonomy_Paper_v21.0_2_.pdf)

### Inferences

**1. Immediate claiming is forced, but only for contested orders.**
- All the batching and postponement results come from *monopoly* settings, where a delayed request stays available.
- Here rivals claim 92–97% of orders in the release tick, and a tie goes to the fastest truck. Delaying the claim on a contested order therefore loses it with near certainty.
- Batching or postponement can still pay off in two cases:
  - *uncontested* orders, where no rival truck can beat our ETA;
  - deciding *which of our trucks* takes an order we have already claimed.

**2. Use DiDi's advantage idea for edge weights.**
- When several of our trucks could take a set of new orders in the same tick, solve a small assignment (Hungarian or greedy on marginal insertion cost).
- Add a term for the value of where each truck ends up, e.g. close to the shop or the high-release area. Do not just pick the nearest truck.

**3. Branke's result is a warning about idle waiting.**
- For a single vehicle, waiting does not help. With few trucks and many arrivals, the expected gain from waiting is low.
- In this game, "waiting" means holding a loaded truck at the shop for more orders. That is the fill-vs-leave trade-off in Q4, not a free option.

**4. Repositioning maps to timing of shop returns.**
- Bertsimas–van Ryzin positioning (minimize expected distance to the next request) maps here to *being at or near the shop when releases happen*, since orders are loaded at the shop.
- This implies keeping trip lengths and return times staggered, so that some truck is always close to ready when new orders appear.
- This is an inference; I found no source that tests it in a loading-at-depot setting.

### Gaps
- I did not retrieve DiDi's quantified A/B gains from batching plus value-based matching over greedy. The pages I read gave no numbers.
- I did not read the full Ulmer RMDP results, so I do not know how much of the 9.1% comes from postponement versus bundling.
- No source studied batching when a **rival can take the request during the delay window**. That is the key difference from this game.

## Q2. Choosing which orders to contest when a rival may be closer, and literature on fleets competing for the same requests

### Takeaway
I found **no operations-research paper that models several fleets racing to claim the same dynamic request under a fastest-wins rule**. The closest evidence comes from AI competitions.

Halite III bots resolve target contention by "closer ship wins, the other picks something else". In 4-player games they treated contested squares as a repeated chicken game: being always aggressive wins against cautious players but is ruinous when two aggressive players meet. The best results came from modelling each opponent's tendency, not from a fixed aggressive or cautious rule.

The transferable rule is to claim an order when our ETA beats every rival's ETA, or when P(win) × value exceeds the opportunity cost of the claim. Track per-rival behaviour to estimate P(win).

### Cited Findings

**Contention resolution in Halite III (6th place)**
- "Every miner scores every square on the map, and sets its destination to be the square with the best score. **If two miners pick the same square, the one who is closer wins and the other one has to pick a different square.**" — [TheDuck314 Halite III post-mortem](https://github.com/TheDuck314/halite2018)

**Assignment instead of greedy (7th place)**
- aidenbenner replaced greedy pair assignment with **Hungarian (min-cost bipartite) matching** of ships to target squares. The goal was to maximize total fleet halite per turn, because two ships often wanted the same target. — [aidenbenner Halite III post-mortem](https://github.com/aidenbenner/halite3)

**The 4-player contested-square "minigame" as a 2×2 game**
- If you know the enemy will stay, you should move. If the enemy will move, you should stay.
- An always-move player (zxqfl) steadily pushed back always-stay players. When two always-move players met (zxqfl and TonyK), "it often turned out quite badly for both."
- TheDuck314's first fix was a strict improvement. Stay cautious by default, but always move against opponents whom a `PlayerAnalyzer` has classified as always-stay. Exploiting cautious opponents gave "a small boost."
- He then trained a neural net to predict per-square enemy move probabilities, and moved when a square was ≥98% safe. It "seemed to have basically no impact on mu" but made the bot harder to exploit.
- Source: [TheDuck314](https://github.com/TheDuck314/halite2018)

**Collision decisions depend on local numbers and stakes**
- TheDuck314 counted (allied − enemy) ships within radius 8 and accepted collisions only when this count was positive. Widening the radius from small to 8 gave "big self-play improvements."
- In 4-player games, he rammed only late in the game and under stricter conditions.
- Source: [TheDuck314](https://github.com/TheDuck314/halite2018)
- aidenbenner's `should_collide` asks several questions:
  - Is our closest friendly ship within 2 steps of the enemy's closest ship (`paldist > 2 + enemydist → false`)?
  - Is the haul worth at least 300?
  - Is our own cargo above 700, so that we would not risk it?
  - Are friends ≥ enemies nearby?
- 4-player constraints were stricter than 2-player ones. — [aidenbenner](https://github.com/aidenbenner/halite3)

**Mutual non-aggression**
- In Halite III 4-player games, inspiration created a quasi-cooperative incentive: "you want to sort of mutually inspire your partners". This was compared with the non-aggression pact in Halite II. — [aidenbenner](https://github.com/aidenbenner/halite3)

**Lux AI (deep reinforcement learning winner)**
- Toad Brigade's agent first learned resource *denial* (a "scorched earth" strategy that consumed resources without regard for its own survival). This won a sprint prize until a rules change.
- It ended up "surrounding and defending the available resources … infiltrating and stealing the opponent's resources when given the opportunity."
- Source: [Toad Brigade's approach, Kaggle Lux AI 2021](https://www.kaggle.com/c/lux-ai-2021/discussion/294993)

**Competing platforms in economics**
- In Bryan & Gans' model, rideshare platforms compete by choosing both price and "the extent of idleness", i.e. how many idle drivers they keep to cut pickup times. I saw only the abstract. — [NBER w24806](https://www.nber.org/system/files/working_papers/w24806/w24806.pdf)
- Duopoly ride-hailing with intraday competition is an active topic. I saw only the snippet. — [Yang et al. 2026, TR-C](https://www.sciencedirect.com/science/article/pii/S0968090X26001610)
- A legal and economic review notes that riders multi-home and "request a ride from the company that has a driver closer by". This is the same fastest-wins dynamic as in this game. — [California Lawyers Association, Let Me Ride](https://calawyers.org/publications/antitrust-unfair-competition-law/competition-fall-2019-vol-29-no-2-let-me-ride-no-short-cuts-in-the-antitrust-analysis-of-ride-hailing/)

**Competitive VRP models**
- The papers found are static. They rank carriers by arrival time or cost, and none is about online claiming. — [Hafezalkotob 2017, VRP in competitive environment](https://www.jise.ir/article_41764.html); [competitive VRPTW solved by simulated annealing](https://www.researchgate.net/publication/251547977_A_new_mathematical_model_for_a_competitive_vehicle_routing_problem_with_time_windows_solved_by_simulated_annealing)

### Inferences

**1. Expected-value claim rule.** This is directly analogous to Halite's "closer wins" resolution.
- For each new order, estimate each rival's best ETA and compare it with our best ETA.
- Claim when `P(win) × (value + on-time bonus) − (1 − P(win)) × cost_of_lost_claim − opportunity_cost > 0`.
- Our own notes say lost contested claims cost almost nothing. If so, the binding cost is **opportunity cost**: a truck kept waiting at the shop or routed for an order it will not get. It is not the claim itself.

**2. Lost claims hurt through what the truck does next.**
- Our 333 lost contested claims went with a drop to ~2.9 orders per trip. That points to the damage being *downstream*: trucks plan or wait around claims they then lose.
- Halite's pattern is "the other ship re-routes immediately". It suggests two changes:
  - never let a pending contested claim block departure or route planning;
  - plan as if contested claims will be lost, and treat wins as a bonus.

**3. Per-rival modelling.**
- TheDuck314's PlayerAnalyzer classified opponents as cautious or aggressive. Here, count per rival how often they claim orders at each distance band from their shop, and how often they win our contests.
- Avoid contests against rivals who reliably win them, typically those whose shops are nearer to that area. Contest freely in areas where rivals rarely claim.
- This is an inference. Halite's evidence is only a "small boost", and the NN version gave no measurable gain.

**4. Aggressive copy-cat claiming is the "always-move" strategy.**
- Halite found that always-move against always-move is ruinous for both. With ~9 bots, several of which already claim 92–97% immediately, adding another always-claim bot loses on contested orders.
- This matches our finding that aggressive copies lose.

**5. Look for niches instead of racing for contested orders.**
- Lux AI and Halite both show that defending or occupying your own resource area beats contesting everything.
- The analogue is to dominate the orders where our shop is geometrically closest, and to bundle these efficiently.
- This fits our finding that supply of orders is the binding constraint: the gain is in serving all orders *we can win* cheaply. Additional contested orders add little.

### Gaps
- I found no OR or economics paper on online, simultaneous, fastest-wins claiming of the same request by several fleets. The closest are the duopoly ride-hailing models, and I read only their abstracts.
- I found no source that quantifies the win rate of "only claim when nearest" against "claim everything" in any competition.
- Halite III's collision game differs from this game:
  - In Halite, both players lose ships in a mutual "move". Here a lost claim costs little.
  - In Halite, the outcome depends on simultaneous moves. Here a deterministic ETA rule decides.
  - So the chicken-game payoffs only partly transfer. The game here is closer to a first-price race in which the faster truck always wins.

## Q3. What winning entries in similar AI competitions did

### Takeaway
Top entries in Halite III and Hash Code 2018 used **simple, well-tuned scoring heuristics** plus assignment or local repair, not deep search.
- Halite III: rate-based target scoring (value per total trip turn), Hungarian or greedy-with-contention assignment, hysteresis against target switching, and planned "phantom" dropoffs.
- Hash Code: greedy plus local search.

Improvement came from:
- replay analysis of the worst losses;
- large batches of self-play;
- testing against mixed generations of bots, because identical bots bias results.

Lux AI's winner was the exception, using deep RL.

### Cited Findings

**Halite III, scoring (TheDuck314, 6th)**
- The score is the estimated turns to deliver a full load: `distance to square + estimated fill time + distance square→dropoff`.
- Two tweaks were key:
  - Distance to the square is multiplied by **1.75**.
  - The ship **stays unless the target has more than 3× the current square's halite**. Without this, ships were "way too eager to abandon the current square".
- Inspired squares are simply treated as having triple halite.
- Source: [TheDuck314](https://github.com/TheDuck314/halite2018)
- Trying to "explicitly model the whole trip and search over possible mining paths" did not yield anything good, so the simple formula stayed. — [TheDuck314](https://github.com/TheDuck314/halite2018)

**Halite III, partial loads and returning**
- A ship goes into Return mode at **950/1000 halite**, i.e. 95% full. It may choose a slightly farther dropoff in a richer region. — [TheDuck314](https://github.com/TheDuck314/halite2018)
- aidenbenner's cost function loops over 0–4 extra mining turns. It computes `(mined − travel_cost) / (1 + turns_to + turns_back + i)` and takes the **max over i**. In effect it picks how long to stay so as to maximize halite per total trip turn. — [aidenbenner](https://github.com/aidenbenner/halite3)
- Returning ships also "pick up if the value of the square is over a certain threshold", i.e. they grab cheap extras on the way home. — [aidenbenner](https://github.com/aidenbenner/halite3)

**Halite III, dropoffs**
- Planned future dropoffs count as real ones in the scoring (phantom dropoffs). Both authors credit this with big gains.
  - aidenbenner: "significant improvements".
  - TheDuck314: the target number of dropoffs was `A + B × ships`, tuned per map size and player count.
- Source: [aidenbenner](https://github.com/aidenbenner/halite3); [TheDuck314](https://github.com/TheDuck314/halite2018)

**Halite III, traffic**
- Ships are assigned a purpose (Mine, Return, Flee, Ram, Stuck), and higher-priority purposes win move conflicts.
- A returning ship may swap with a stationary miner, which prevents jams at the dropoff.
- Source: [TheDuck314](https://github.com/TheDuck314/halite2018)
- Hungarian matching on one-step moves gives collision-free movement. — [aidenbenner](https://github.com/aidenbenner/halite3)

**Halite III, process**
- TheDuck314 compiled to C++ for test speed.
- He downloaded online games and sorted losses by `(winner halite)/(my halite)` to review the worst first.
- He used a large AWS spot instance for self-play batches.
- He committed only changes that were "clearly better in self-play, or were even in self-play and I had a strong belief would help against real opponents."
- Source: [TheDuck314](https://github.com/TheDuck314/halite2018)
- aidenbenner tested 4-player games with **two bots of the current generation and two of the previous**. Identical copies "mirror each other's moves" and distort results.
- He also notes there was "no real rock paper scissors element", so local wins transferred to the ladder.
- Source: [aidenbenner](https://github.com/aidenbenner/halite3)
- In 2-player games, mirroring the opponent's ship count was a "never be worse" strategy. In 4-player games, an EMA estimate of the value of a ship was "just as good as naive tactics". — [aidenbenner](https://github.com/aidenbenner/halite3)

**Hash Code 2018 "Self-driving rides"** (assign rides to cars; a bonus for starting on time)
- A single greedy rule scored **49,200,122**, against 49,275,052 for a 55th-place team. The rule: repeatedly pick the (car, ride) pair that still scores points and has the **minimal start time**. The idea is that "every car is idle for as little time as possible."
- The **2nd place** team used greedy initial schedules plus random local search:
  - clear one car's schedule and greedily refill it;
  - insert an unserved ride at every position in every car's schedule, dropping rides that become infeasible.
- For the bonus-heavy dataset, one team processed rides in order of start time and gave each to the car able to start earliest.
- A commenter drew the "KISS" lesson.
- Source: [Codeforces blog 58118](https://codeforces.com/blog/entry/58118)

**Lux AI 2021 winner (Toad Brigade)**
- Deep RL trained in self-play, with a model that improved near-continuously.
- Learned behaviours included resource denial, defending forests, and building cities late in the game.
- Source: [Kaggle discussion](https://www.kaggle.com/c/lux-ai-2021/discussion/294993)

### Inferences

**1. Score orders and bundles by value per total trip time.**
- The Halite ranking is `(orders × 120 + bonuses) / (time to load + drive + return)`, the trip *rate*. Do not use raw order count or nearest distance.
- Choose departure by maximizing that rate over "leave now / wait k more ticks", as in aidenbenner's loop over i.

**2. Add hysteresis.**
- TheDuck314 multiplied distance by 1.75 and required the target to be 3× better before switching.
- The analogue: require a clear margin before abandoning a planned bundle or route for a marginally better one. This guards against thrashing on every new release.

**3. Plan with phantom resources.**
- The analogue of phantom dropoffs is to count orders likely to be released soon in an area as part of the expected trip value.
- This applies only where we would win them, e.g. near our shop.

**4. Mixed-generation testing.**
- aidenbenner's point that identical bots mirror each other supports our rule that self-play alone is not enough.
- Test against several different opponent types.

**5. Greedy minimal-idle plus local repair as a baseline.**
- Hash Code shows that "minimize truck idle time" plus insertion or repair heuristics gets within a fraction of a percent of top scores in an offline ride-assignment problem with on-time bonuses.
- Caveat: Hash Code is offline with full information and no rivals.

### Gaps
- I did not retrieve Halite III 1st/2nd place post-mortems (teccles, ReCurse). The forum collection is linked from TheDuck314's README at forums.halite.io but was not fetched.
- I did not retrieve post-mortems for Halite I/II, Halite IV, Kore 2022, Battlecode, Russian AI Cup, Riddles.io or Screeps. Kaggle pages are JavaScript-heavy, and searches returned no readable writeups within the call budget.
- The Lux AI deep RL result is not directly actionable without a simulator and a large compute budget.

## Q4. Filling a truck vs. leaving early

### Takeaway
The best-evidenced rule is to **maximize delivered value per unit of total cycle time**, not load.
- Halite III bots returned at about 95% full, with a cost function that explicitly chooses how many extra turns to spend topping up.
- Hash Code's best simple rule minimized vehicle idle time.
- Meal-delivery research uses postponement only within time buffers.

In a supply-limited, contested game this points toward leaving earlier, with fewer orders, whenever waiting adds orders slower than the fleet's average delivery rate.

### Cited Findings

**Halite III**
- Ships return at 950/1000 (95%) capacity. They were not sent home with small partial loads by default. — [TheDuck314](https://github.com/TheDuck314/halite2018)
- Staying is decided by maximizing `value / (1 + turns_to + turns_back + i)` over extra steps i. This is a rate-maximizing stopping rule. Value is capped by capacity, and fill rate falls as the square depletes (×0.75 per turn). — [aidenbenner](https://github.com/aidenbenner/halite3)
- Ships top up on the way home only when the extra is above a threshold. — [aidenbenner](https://github.com/aidenbenner/halite3)

**Hash Code 2018**
- Minimizing each car's idle time between rides was close to state of the art for a fleet with on-time bonuses. — [Codeforces blog 58118](https://codeforces.com/blog/entry/58118)

**Meal delivery**
- Postponement plus time buffers ("cost function approximation") beat a priori policies in the restaurant meal delivery problem. Bundling and postponement are a central focus of the meal-delivery literature. — [Ulmer et al. snippet](https://www.researchgate.net/publication/320356850_The_Restaurant_Meal_Delivery_Problem_Dynamic_Pickup_and_Delivery_with_Deadlines_and_Random_Ready_Times); [Mousavi et al. 2024, ADP for pickup and delivery](https://www.sciencedirect.com/science/article/pii/S0191261524001516)

**Waiting**
- For a single vehicle, waiting for a future request is never optimal. With several vehicles it can be. — [Branke et al.](https://d-nb.info/1246015668/34)

### Inferences

**1. Rule of thumb: when to leave.**
- Leave when `expected value of orders that would be added by waiting Δ ticks / Δ` is lower than `current bundle value / remaining trip time`, i.e. when the marginal rate falls below the average rate.
- This is aidenbenner's max-over-i loop applied to waiting at the shop.
- If more than 92% of orders are claimed in the release tick by others, the expected inflow per waiting tick is small. That argues against long waits to fill.

**2. Why the Halite "go nearly full" result may not transfer.**
- Halite's resource was abundant and uncontested per square.
- Here, supply is binding and contested, so the fill rate at the shop is low.
- Our 2.9 orders per trip may be a symptom of supply, not a policy error. Waiting longer to raise it may lower total score.

**3. On-time bonuses favour early departure.**
- The bonus works like the Hash Code ride bonus. Waiting adds lateness risk to every order already loaded.
- This favours leaving early for bundles with deadlines.

**4. Combine departure with positioning.**
- Leaving early also means returning earlier. Per Bertsimas–van Ryzin-style positioning, the truck is then back at the shop sooner, ready to win the next release races near the shop.
- This is an inference; it has not been tested.

### Gaps
- I found no source that gives an empirical optimal fill fraction for a depot-loading fleet competing for orders against rivals.
- The marginal value theorem, from optimal foraging, is the classic formal version of rule 1, but I did not fetch a source for it in this session.
- I found no quantitative result on how loading time at the depot (a fixed cost per trip) shifts the fill-vs-leave optimum. A larger fixed cost per trip favours fuller trucks. Its size in this game must be measured locally.
