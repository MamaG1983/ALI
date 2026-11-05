"""Ablation only: run the unchanged v4.1 candidate with its round cap filter disabled."""
import bot

decide = bot.decide_actions


def without_endgame(state):
    return decide({**state, "max_rounds": bot.INF})


if __name__ == "__main__":
    bot.decide_actions = without_endgame
    bot.main()
