"""Persistent multiplayer rooms. Versioned writes work across Gunicorn workers."""
import json
import time

from flask import Blueprint, abort, jsonify, render_template, request
from sqlalchemy.exc import IntegrityError

from CTFd.models import db
from CTFd.utils.decorators import authed_only
from CTFd.utils.user import get_current_user
from .engine import InvalidMove, move, new_game, public_state


class DurakRoom(db.Model):
    __tablename__ = "durak_rooms"
    id = db.Column(db.Integer, primary_key=True)
    host_id = db.Column(db.Integer, nullable=False, index=True)
    guest_id = db.Column(db.Integer, index=True)
    host_name = db.Column(db.String(128), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="waiting", index=True)
    state = db.Column(db.Text, nullable=False, default="{}")
    version = db.Column(db.Integer, nullable=False, default=0)
    updated = db.Column(db.Float, nullable=False, default=time.time)


class DurakSeat(db.Model):
    __tablename__ = "durak_seats"
    # A database constraint prevents simultaneous creation/joining of two rooms.
    user_id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey("durak_rooms.id", ondelete="CASCADE"), nullable=False, index=True)


def load(app):
    with app.app_context():
        db.metadata.create_all(bind=db.engine, tables=[DurakRoom.__table__, DurakSeat.__table__], checkfirst=True)
    app.config["DURAK_ENABLED"] = True
    app.jinja_env.globals["durak_enabled"] = True
    bp = Blueprint("durak", __name__, template_folder="templates", static_folder="assets", url_prefix="/durak")

    @bp.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    def user():
        current = get_current_user()
        if not current or current.banned:
            abort(403)
        return current

    def error(message, code=400):
        db.session.rollback()
        return jsonify(error=message), code

    def payload(room, uid):
        result = dict(id=room.id, status=room.status, version=room.version, updated=room.updated, host=room.host_name)
        state = json.loads(room.state)
        if state.get("players"):
            result.update(public_state(state, 0 if uid == room.host_id else 1))
        return result

    @bp.route("")
    @authed_only
    def page():
        user()
        return render_template("durak.html", title="Дурак")

    @bp.route("/api/lobby")
    @authed_only
    def lobby():
        current = user()
        seat = db.session.get(DurakSeat, current.id)
        rooms = DurakRoom.query.filter_by(status="waiting").filter(DurakRoom.updated > time.time() - 1800).order_by(DurakRoom.id.desc()).limit(50).all()
        return jsonify(rooms=[dict(id=r.id, host=r.host_name) for r in rooms], room_id=seat.room_id if seat else None)

    @bp.route("/api/rooms", methods=["POST"])
    @authed_only
    def create():
        current = user()
        room = DurakRoom(host_id=current.id, host_name=current.name)
        db.session.add(room)
        db.session.flush()
        db.session.add(DurakSeat(user_id=current.id, room_id=room.id))
        try:
            db.session.commit()
        except IntegrityError:
            return error("У вас уже есть комната. Вернитесь в неё или выйдите.", 409)
        return jsonify(payload(room, current.id)), 201

    @bp.route("/api/rooms/<int:rid>")
    @authed_only
    def read(rid):
        current = user()
        room = db.session.get(DurakRoom, rid)
        if not room or current.id not in (room.host_id, room.guest_id):
            abort(404)
        return jsonify(payload(room, current.id))

    @bp.route("/api/rooms/<int:rid>", methods=["POST"])
    @authed_only
    def action(rid):
        current = user()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error("Нужен JSON с ходом")
        room = db.session.get(DurakRoom, rid)
        if not room:
            abort(404)
        version = room.version
        kind = data.get("action")
        values = dict(version=version + 1, updated=time.time())
        if kind == "join":
            if room.status != "waiting" or room.host_id == current.id:
                return error("Комната уже занята", 409)
            if room.updated < time.time() - 1800:
                return error("Срок ожидания комнаты истёк", 409)
            state = new_game([dict(id=room.host_id, name=room.host_name), dict(id=current.id, name=current.name)])
            values.update(guest_id=current.id, status="playing", state=json.dumps(state))
            db.session.add(DurakSeat(user_id=current.id, room_id=rid))
        else:
            if current.id not in (room.host_id, room.guest_id):
                abort(404)
            if type(data.get("version")) is not int or data["version"] != version:
                return error("Стол изменился. Повторите ход.", 409)
            if room.status == "waiting" and kind == "leave":
                values["status"] = "finished"
            elif room.status == "playing":
                state = json.loads(room.state)
                player = 0 if current.id == room.host_id else 1
                try:
                    if kind == "timeout":
                        # Only the player waiting for an opponent may claim a timeout.
                        turn = state["attacker"] if state["taking"] or not state["table"] or all(p[1] is not None for p in state["table"]) else 1 - state["attacker"]
                        if time.time() - room.updated < 180 or turn == player:
                            raise InvalidMove("Тайм-аут доступен после трёх минут ожидания соперника")
                        state.update(finished=True, loser=1 - player, message="Время ожидания истекло")
                    else:
                        move(state, player, kind, data.get("card"), data.get("target"))
                except InvalidMove as exc:
                    return error(str(exc))
                values.update(state=json.dumps(state), status="finished" if state["finished"] else "playing")
            else:
                return error("Партия уже завершена", 409)
        try:
            changed = DurakRoom.query.filter_by(id=rid, version=version).update(values, synchronize_session=False)
            if changed != 1:
                return error("Другой игрок уже сделал ход. Повторите действие.", 409)
            if values.get("status") == "finished":
                DurakSeat.query.filter_by(room_id=rid).delete(synchronize_session=False)
            db.session.commit()
        except IntegrityError:
            return error("У вас уже есть комната", 409)
        db.session.expire_all()
        return jsonify(payload(db.session.get(DurakRoom, rid), current.id))

    app.register_blueprint(bp)
