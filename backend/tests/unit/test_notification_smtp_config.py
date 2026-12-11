from types import SimpleNamespace

from app.core.config import Settings
from app.db.models.notifications import NotificationSetting
from app.modules.notifications.smtp import get_smtp_config, resolve_notification_overrides, smtp_status
from app.schemas.notifications.request import NotificationSettingsRequest


def test_smtp_username_accepts_smtp_user_alias():
    config = Settings(_env_file=None, SMTP_USER="alias@example.com")
    assert config.SMTP_USERNAME == "alias@example.com"


def test_smtp_config_falls_back_to_env(monkeypatch):
    monkeypatch.setattr(
        "app.modules.notifications.smtp.settings",
        SimpleNamespace(
            SMTP_HOST="smtp.env.test",
            SMTP_PORT=2525,
            SMTP_USERNAME="env@example.com",
            SMTP_PASSWORD="env-secret",
            SMTP_USE_TLS=True,
            SMTP_FROM_EMAIL="env-from@example.com",
            SMTP_FROM_NAME="Env School",
        ),
    )

    config = get_smtp_config(None)
    assert config == {
        "host": "smtp.env.test",
        "port": 2525,
        "username": "env@example.com",
        "password": "env-secret",
        "use_tls": True,
        "from_email": "env-from@example.com",
        "from_name": "Env School",
    }

    setting = NotificationSetting(smtp_host="smtp.db.test", smtp_use_tls=False)
    config = get_smtp_config(setting)
    assert config["host"] == "smtp.db.test"
    assert config["port"] == 2525
    assert config["username"] == "env@example.com"
    assert config["password"] == "env-secret"
    assert config["use_tls"] is False
    assert config["from_email"] == "env-from@example.com"
    assert config["from_name"] == "Env School"


def test_smtp_status_reflects_effective_config(monkeypatch):
    monkeypatch.setattr(
        "app.modules.notifications.smtp.settings",
        SimpleNamespace(
            SMTP_HOST="smtp.env.test",
            SMTP_PORT=587,
            SMTP_USERNAME="env@example.com",
            SMTP_PASSWORD="env-secret",
            SMTP_USE_TLS=True,
            SMTP_FROM_EMAIL="env-from@example.com",
            SMTP_FROM_NAME="Env School",
        ),
    )
    assert smtp_status(None) == "configured"
    assert smtp_status(NotificationSetting(smtp_password=None)) == "configured"

    monkeypatch.setattr("app.modules.notifications.smtp.settings.SMTP_PASSWORD", "")
    assert smtp_status(NotificationSetting(smtp_username="db@example.com")) == "incomplete"

    monkeypatch.setattr("app.modules.notifications.smtp.settings.SMTP_HOST", "")
    assert smtp_status(None) == "missing"


def test_masked_password_keeps_existing_database_secret(monkeypatch):
    monkeypatch.setattr(
        "app.modules.notifications.smtp.settings",
        SimpleNamespace(
            SMTP_HOST="smtp.env.test",
            SMTP_PORT=587,
            SMTP_USERNAME="env@example.com",
            SMTP_PASSWORD="env-secret",
            SMTP_USE_TLS=True,
            SMTP_FROM_EMAIL="env-from@example.com",
            SMTP_FROM_NAME="Env School",
        ),
    )
    setting = NotificationSetting(smtp_password="db-secret")
    payload = NotificationSettingsRequest(smtp_password="********")

    overrides = resolve_notification_overrides(payload, setting)
    assert overrides["smtp_password"] == "db-secret"
