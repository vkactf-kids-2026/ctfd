from pathlib import Path

from CTFd.models import Awards, Challenges, Flags, Teams, Users
from CTFd.utils import get_config
from tests.helpers import create_ctfd, destroy_ctfd


def test_clean_install_has_no_demo_data():
    app = create_ctfd(setup=False)
    try:
        with app.app_context():
            for model in (Users, Teams, Challenges, Flags, Awards):
                assert model.query.count() == 0
            assert not get_config("setup")
            with app.test_client() as client:
                response = client.get("/")
                assert response.status_code == 302
                assert response.location.endswith("/setup")
                assert client.get("/setup").status_code == 200
    finally:
        destroy_ctfd(app)


def test_custom_assets_survive_theme_build():
    theme = Path(__file__).resolve().parents[1] / "CTFd/themes/core"
    sources = list((theme / "assets/kids").rglob("*"))
    assert len([path for path in sources if path.is_file()]) >= 15
    for source in sources:
        if source.is_file():
            result = theme / "static" / source.relative_to(theme / "assets/kids")
            assert result.is_file(), str(result)
            assert source.read_bytes() == result.read_bytes(), str(result)


def test_https_session_cookie():
    app = create_ctfd()
    try:
        app.config["SESSION_COOKIE_SECURE"] = True
        with app.test_client() as client:
            response = client.get("/login")
            cookie = response.headers.get("Set-Cookie", "")
            assert "Secure" in cookie
            assert "HttpOnly" in cookie
            assert "SameSite=Lax" in cookie
    finally:
        destroy_ctfd(app)
