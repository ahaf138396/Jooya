from radar.config import Settings
from radar.domain.models import User
from radar.infra import bootstrap


def test_development_bootstrap_is_idempotent_and_seeds_admin(monkeypatch):
    state = {"tables": set(), "created": 0, "stamped": 0, "users": []}

    class FakeInspector:
        def get_table_names(self):
            return list(state["tables"])

    class FakeQuery:
        def filter(self, *_args):
            return self

        def first(self):
            return state["users"][0] if state["users"] else None

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def query(self, _model):
            return FakeQuery()

        def add(self, user):
            state["users"].append(user)

        def commit(self):
            return None

    def create_all(*, bind):
        state["created"] += 1

    def stamp(_config, revision):
        assert revision == "head"
        state["stamped"] += 1
        state["tables"].add("alembic_version")

    monkeypatch.setattr(bootstrap, "inspect", lambda _bind: FakeInspector())
    monkeypatch.setattr(bootstrap.Base.metadata, "create_all", create_all)
    monkeypatch.setattr(bootstrap, "SessionLocal", lambda *, bind: FakeSession())
    monkeypatch.setattr(bootstrap, "hash_password", lambda value: f"hashed:{value}")
    monkeypatch.setattr(bootstrap.command, "stamp", stamp)

    settings = Settings(
        env="dev",
        radar_initial_admin_password="InitialPassword9!",
    )
    bootstrap.bootstrap_development_database(settings, bind=object())
    bootstrap.bootstrap_development_database(settings, bind=object())

    assert state["created"] == 1
    assert state["stamped"] == 1
    assert len(state["users"]) == 1
    admin = state["users"][0]
    assert isinstance(admin, User)
    assert admin.username == "admin"
    assert admin.password_hash == "hashed:InitialPassword9!"
    assert admin.must_change_password is True
