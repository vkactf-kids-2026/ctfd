import time

import pytest

from CTFd.models import Awards, Solves, db
from CTFd.plugins.durak import DurakRoom
from CTFd.plugins.durak.engine import InvalidMove, beats, move, new_game, public_state
from tests.helpers import create_ctfd, destroy_ctfd, login_as_user, register_user


def state():
    return dict(players=[{"id": 1, "name": "A"}, {"id": 2, "name": "B"}],
                hands=[[0, 1, 9], [2, 10, 18]], deck=[35, 34, 33, 32, 31],
                trump=27, attacker=0, table=[], taking=False, limit=3,
                finished=False, loser=None, message="")


def test_deal_is_complete_and_private():
    s = new_game([{"id": 1}, {"id": 2}])
    assert sorted(s["deck"] + s["hands"][0] + s["hands"][1]) == list(range(36))
    assert len(s["deck"]) == 24
    visible = public_state(s, 0)
    assert not {"hands", "deck"} & visible.keys()
    assert visible["hand"] == public_state(s, 0)["hand"]
    assert len(visible["hand"]) == 6 and visible["opponent_count"] == 6


def test_defense_throw_and_refill_order():
    s = state()
    move(s, 0, "attack", 0)
    with pytest.raises(InvalidMove):
        move(s, 0, "end")
    with pytest.raises(InvalidMove):
        move(s, 1, "defend", 18, 0)
    move(s, 1, "defend", 2, 0)
    move(s, 0, "attack", 9)  # Same rank as the opening six.
    move(s, 1, "defend", 10, 1)
    move(s, 0, "end")
    assert s["hands"][0] == [1, 31, 32, 33, 34, 35]
    assert s["hands"][1] == [18]
    assert s["attacker"] == 1 and s["limit"] == 6


def test_take_allows_throw_and_preserves_attacker():
    s = state()
    move(s, 0, "attack", 0)
    move(s, 1, "take")
    move(s, 0, "attack", 9)
    with pytest.raises(InvalidMove):
        move(s, 1, "defend", 2, 0)
    move(s, 0, "end")
    assert s["attacker"] == 0
    assert 0 in s["hands"][1] and 9 in s["hands"][1]


def test_rank_limit_turn_and_card_ownership():
    for player, action, card, target in [(1,"attack",2,None), (0,"attack",35,None), (1,"take",None,None)]:
        with pytest.raises(InvalidMove):
            move(state(), player, action, card, target)
    s = state()
    move(s, 0, "attack", 0)
    with pytest.raises(InvalidMove):
        move(s, 0, "attack", 1)
    s["limit"] = 1
    with pytest.raises(InvalidMove):
        move(s, 0, "attack", 9)
    assert beats(27, 26, 27)
    assert not beats(26, 27, 27)


@pytest.mark.parametrize("defense,loser", [(1,None), (2,1)])
def test_last_cards_finish_or_draw(defense, loser):
    s = state()
    s.update(deck=[], hands=[[0], [1] if defense==1 else [1,2]])
    move(s, 0, "attack", 0)
    move(s, 1, "defend", defense, 0)
    move(s, 0, "end")
    assert s["finished"] and s["loser"] == loser


@pytest.fixture
def game_app():
    app = create_ctfd(enable_plugins=True)
    register_user(app, name="alice", email="alice@example.com")
    register_user(app, name="bob", email="bob@example.com")
    register_user(app, name="eve", email="eve@example.com")
    yield app
    destroy_ctfd(app)


def test_rooms_auth_privacy_csrf_and_versions(game_app):
    app = game_app
    with app.test_client() as anonymous:
        assert anonymous.get("/durak").status_code == 302
        assert anonymous.get("/durak/api/lobby", headers={"Content-Type":"application/json"}).status_code == 403
    alice = login_as_user(app, "alice")
    bob = login_as_user(app, "bob")
    eve = login_as_user(app, "eve")
    page = alice.get("/durak")
    assert page.status_code == 200
    assert b'href="/durak"' in page.data
    assert alice.post("/durak/api/rooms", data="{}", content_type="application/json").status_code == 403
    first = alice.post("/durak/api/rooms", json={})
    assert first.status_code == 201
    rid = first.json["id"]
    path = f"/durak/api/rooms/{rid}"
    assert alice.post("/durak/api/rooms", json={}).status_code == 409
    assert bob.get("/durak/api/lobby").json["rooms"][0]["id"] == rid
    assert bob.post(path, json={"action":"join"}).status_code == 200
    assert eve.post(path, json={"action":"join"}).status_code == 409
    assert eve.get(path).status_code == 404
    assert eve.post(path, json={"action":"leave", "version":1}).status_code == 404
    visible = alice.get(path).json
    assert "deck" not in visible and "hands" not in visible
    assert visible["deck_count"] == 24 and len(visible["hand"]) == 6
    assert alice.get("/durak/api/lobby").json["room_id"] == rid
    assert alice.post(path, json={"action":"leave", "version":0}).status_code == 409
    assert alice.post(path, json={"action":"timeout", "version":1}).status_code == 400
    assert alice.post(path, json={"action":"leave", "version":1}).json["finished"]
    assert bob.get(path).json["finished"]
    assert alice.get("/durak/api/lobby").json["room_id"] is None
    assert bob.get("/durak/api/lobby").json["room_id"] is None
    with app.app_context():
        assert Solves.query.count() == 0 and Awards.query.count() == 0


def test_cancel_and_timeout(game_app):
    alice = login_as_user(game_app, "alice")
    bob = login_as_user(game_app, "bob")
    rid = alice.post("/durak/api/rooms", json={}).json["id"]
    path = f"/durak/api/rooms/{rid}"
    assert alice.post(path, json={"action":"leave", "version":0}).status_code == 200
    rid = alice.post("/durak/api/rooms", json={}).json["id"]
    path = f"/durak/api/rooms/{rid}"
    result = bob.post(path, json={"action":"join"}).json
    clients = [alice, bob]
    attacker = result["attacker"]
    with game_app.app_context():
        DurakRoom.query.filter_by(id=rid).update({"updated":time.time()-181})
        db.session.commit()
    assert clients[attacker].post(path, json={"action":"timeout", "version":1}).status_code == 400
    result = clients[1-attacker].post(path, json={"action":"timeout", "version":1})
    assert result.status_code == 200 and result.json["loser"] == attacker


def test_full_game_conserves_cards_and_finishes():
    # Simulate legal players, including taking and throwing, through the full deck.
    for _ in range(12):
        s = new_game([{"id":1},{"id":2}])
        discarded = []
        for turn in range(3000):
            if s["finished"]:
                break
            a, d = s["attacker"], 1-s["attacker"]
            if not s["table"]:
                move(s, a, "attack", s["hands"][a][0])
            elif s["taking"] or all(p[1] is not None for p in s["table"]):
                if not s["taking"]:
                    discarded.extend(c for p in s["table"] for c in p)
                move(s, a, "end")
            else:
                target = next(i for i,p in enumerate(s["table"]) if p[1] is None)
                candidates = [c for c in s["hands"][d] if beats(c,s["table"][target][0],s["trump"])]
                move(s,d,"defend",candidates[0],target) if candidates else move(s,d,"take")
            all_cards = s["deck"]+s["hands"][0]+s["hands"][1]+[c for p in s["table"] for c in p if c is not None]+discarded
            assert sorted(all_cards) == list(range(36))
        assert s["finished"]
