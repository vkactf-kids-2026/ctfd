"""Two-player, 36-card throwing Durak. No Flask or persistence dependencies."""
import secrets


class InvalidMove(ValueError):
    pass


def new_game(players):
    deck = list(range(36))
    secrets.SystemRandom().shuffle(deck)
    trump = deck[0]
    hands = [[deck.pop() for _ in range(6)] for _ in players]
    trumps = [(c % 9, i) for i, hand in enumerate(hands) for c in hand if c // 9 == trump // 9]
    attacker = min(trumps)[1] if trumps else secrets.randbelow(2)
    return dict(players=players, hands=hands, deck=deck, trump=trump,
                attacker=attacker, table=[], taking=False, limit=6,
                finished=False, loser=None, message="Партия началась")


def beats(card, target, trump):
    return (card // 9 == target // 9 and card % 9 > target % 9) or (
        card // 9 == trump // 9 and target // 9 != trump // 9)


def finish_round(state):
    attacker = state["attacker"]
    defender = 1 - attacker
    if state["taking"]:
        state["hands"][defender].extend(c for pair in state["table"] for c in pair if c is not None)
    for player in (attacker, defender):
        while len(state["hands"][player]) < 6 and state["deck"]:
            state["hands"][player].append(state["deck"].pop())
    empty = [i for i, hand in enumerate(state["hands"]) if not hand]
    if not state["deck"] and empty:
        state["finished"] = True
        state["loser"] = None if len(empty) == 2 else 1 - empty[0]
        state["message"] = "Ничья" if len(empty) == 2 else "Партия завершена"
    if not state["taking"]:
        state["attacker"] = defender
    state["table"] = []
    state["taking"] = False
    state["limit"] = min(6, len(state["hands"][1 - state["attacker"]]))


def move(state, player, action, card=None, target=None):
    if state["finished"]:
        raise InvalidMove("Партия уже завершена")
    if action == "leave":
        state.update(finished=True, loser=player, message="Игрок сдался")
        return
    attacking = player == state["attacker"]
    table = state["table"]
    if action == "attack":
        if not attacking or type(card) is not int or card not in state["hands"][player]:
            raise InvalidMove("Нельзя подкинуть эту карту")
        if len(table) >= state["limit"]:
            raise InvalidMove("Достигнут предел карт в этом заходе")
        ranks = {c % 9 for pair in table for c in pair if c is not None}
        if table and card % 9 not in ranks:
            raise InvalidMove("Подкидывать можно только достоинства, которые есть на столе")
        table.append([card, None])
        state["hands"][player].remove(card)
    elif action == "defend":
        if attacking or state["taking"] or type(target) is not int or not 0 <= target < len(table):
            raise InvalidMove("Выберите карту на столе")
        if type(card) is not int or card not in state["hands"][player] or table[target][1] is not None:
            raise InvalidMove("Нельзя отбиться этой картой")
        if not beats(card, table[target][0], state["trump"]):
            raise InvalidMove("Нужна старшая карта той же масти или козырь")
        table[target][1] = card
        state["hands"][player].remove(card)
    elif action == "take":
        if attacking or not table or state["taking"] or all(pair[1] is not None for pair in table):
            raise InvalidMove("Сейчас нельзя взять карты")
        state["taking"] = True
    elif action == "end":
        if not attacking or not table or (not state["taking"] and any(pair[1] is None for pair in table)):
            raise InvalidMove("Сначала дождитесь защиты или решения взять карты")
        finish_round(state)
    else:
        raise InvalidMove("Неизвестный ход")


def public_state(state, player):
    return {key: state[key] for key in ("players", "trump", "attacker", "table", "taking", "limit", "finished", "loser", "message")} | {
        "hand": sorted(state["hands"][player], key=lambda c: (c // 9 == state["trump"] // 9, c // 9, c % 9)),
        "opponent_count": len(state["hands"][1 - player]), "deck_count": len(state["deck"]), "you": player,
    }
