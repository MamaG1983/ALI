# Picking / loading candidates (isolated from ranked bot)

Baseline: `grocerybot_v2_town/town_ai.py` on
`claude/grocerybot-install-script-sz1wnv` @ `5647aa0`, SHA-256
`e499830386cc7247e19290e9d2a268b78e2825b2599fa2e0fbeb87f0d5f43038`.

These files are **not** the ranked bot. They isolate pick/load ideas from
local `exp-v2` for offline paired measurement only.

| File | Change |
|------|--------|
| `town_ai_bay_pick.py` | Bay-aware robot assignment / sweep only (`robots()` step 3) |
| `town_ai_bay_pick_ready3.py` | Same + fully-loaded ready-hold 5→3 ticks |

Do not update `.github/ranked-bot.sha256`. Do not run ranked from these.
