from crawler.utils.config_loader import get_crawler_user_agent, load_config


def test_load_config_prefers_environment(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://custom:6379/1")
    monkeypatch.setenv("POSTGRES_URL", "postgresql://user:pass@host:1111/dbname")
    monkeypatch.setenv("MONGO_URI", "mongodb://custom:27018/customdb")
    monkeypatch.setenv("MONGO_DB", "customdb")

    config = load_config()

    assert config.redis_url == "redis://custom:6379/1"
    assert config.postgres_url == "postgresql://user:pass@host:1111/dbname"
    assert config.mongo_url == "mongodb://custom:27018/customdb"
    assert config.mongo_db == "customdb"


def test_get_crawler_user_agent_prefers_environment(monkeypatch):
    monkeypatch.setenv("CRAWLER_USER_AGENT", "CustomBot/2.0")

    assert get_crawler_user_agent() == "CustomBot/2.0"


def test_get_crawler_user_agent_falls_back_to_config_file(monkeypatch):
    monkeypatch.delenv("CRAWLER_USER_AGENT", raising=False)

    assert get_crawler_user_agent() == "JooyaBot/1.0"


def test_load_config_reads_limits_from_file(monkeypatch):
    monkeypatch.delenv("CRAWLER_USER_AGENT", raising=False)
    config = load_config()

    assert config.max_pages is None
    assert config.max_depth is None


def test_limits_can_be_enabled_via_environment(monkeypatch):
    monkeypatch.setenv("MAX_DEPTH", "4")
    monkeypatch.setenv("MAX_PAGES", "250")

    config = load_config()

    assert config.max_depth == 4
    assert config.max_pages == 250


def test_near_dup_threshold_from_config_and_env(monkeypatch):
    monkeypatch.delenv("NEAR_DUP_THRESHOLD", raising=False)
    config = load_config()
    assert config.near_dup_threshold == 0.92

    monkeypatch.setenv("NEAR_DUP_THRESHOLD", "0.85")
    config = load_config()
    assert config.near_dup_threshold == 0.85
