from typing import Any, Optional

from app.core.config import settings
from app.db.models.notifications import NotificationSetting

MASKED_SECRETS = {"********", "**********", "••••••••"}
PLACEHOLDER_SECRETS = {"change-me-in-production", "changeme", "your-password", "yourpassword"}


def _missing(value: Any, placeholders: bool = False) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return True
        if placeholders and stripped.lower() in PLACEHOLDER_SECRETS:
            return True
    return False


def _masked(value: Any) -> bool:
    if _missing(value):
        return False
    stripped = str(value).strip()
    return stripped in MASKED_SECRETS or (
        bool(stripped) and all(char in "*•" for char in stripped)
    )


def _first(*values: Any) -> Any:
    for value in values:
        if not _missing(value):
            return value
    return None


def get_env_smtp_config() -> dict[str, Any]:
    return {
        "host": settings.SMTP_HOST or None,
        "port": settings.SMTP_PORT or 587,
        "username": settings.SMTP_USERNAME or None,
        "password": None if _missing(settings.SMTP_PASSWORD, True) else settings.SMTP_PASSWORD,
        "use_tls": bool(settings.SMTP_USE_TLS),
        "from_email": settings.SMTP_FROM_EMAIL or None,
        "from_name": settings.SMTP_FROM_NAME or None,
    }


def get_smtp_config(setting: Optional[NotificationSetting]) -> dict[str, Any]:
    env = get_env_smtp_config()
    if setting is None:
        return env

    db_use_tls = getattr(setting, "smtp_use_tls", None)
    return {
        "host": _first(setting.smtp_host, env["host"]),
        "port": _first(setting.smtp_port, env["port"]),
        "username": _first(setting.smtp_username, env["username"]),
        "password": _first(setting.smtp_password, env["password"]),
        "use_tls": env["use_tls"] if db_use_tls is None or db_use_tls is True else db_use_tls,
        "from_email": _first(setting.smtp_from_email, env["from_email"]),
        "from_name": _first(setting.smtp_from_name, env["from_name"]),
    }


def smtp_is_configured(setting: Optional[NotificationSetting]) -> bool:
    return bool(get_smtp_config(setting)["host"])


def smtp_password_is_configured(setting: Optional[NotificationSetting]) -> bool:
    return not _missing(get_smtp_config(setting)["password"], True)


def smtp_status(setting: Optional[NotificationSetting]) -> str:
    smtp = get_smtp_config(setting)
    if not smtp["host"]:
        return "missing"
    if bool(smtp["username"]) != bool(smtp["password"]):
        return "incomplete"
    return "configured"


def _db_value(setting: Optional[NotificationSetting], field: str) -> Any:
    return getattr(setting, field, None) if setting is not None else None


def _resolve_value(payload: Any, field: str, current: Any, env_value: Any, secret: bool = False) -> Any:
    if field not in payload.model_fields_set:
        return current

    value = getattr(payload, field, None)
    if secret and _masked(value):
        return current
    if _missing(value):
        return None
    if value == env_value:
        return None
    return value


def resolve_notification_overrides(payload: Any, setting: Optional[NotificationSetting]) -> dict[str, Any]:
    env_smtp = get_env_smtp_config()
    tls_value = _resolve_value(
        payload,
        "smtp_use_tls",
        _db_value(setting, "smtp_use_tls"),
        env_smtp["use_tls"],
    )
    return {
        "smtp_host": _resolve_value(payload, "smtp_host", _db_value(setting, "smtp_host"), env_smtp["host"]),
        "smtp_port": _resolve_value(payload, "smtp_port", _db_value(setting, "smtp_port"), env_smtp["port"]),
        "smtp_username": _resolve_value(payload, "smtp_username", _db_value(setting, "smtp_username"), env_smtp["username"]),
        "smtp_password": _resolve_value(
            payload,
            "smtp_password",
            _db_value(setting, "smtp_password"),
            env_smtp["password"],
            True,
        ),
        "smtp_use_tls": tls_value if tls_value is not None else env_smtp["use_tls"],
        "smtp_from_email": _resolve_value(payload, "smtp_from_email", _db_value(setting, "smtp_from_email"), env_smtp["from_email"]),
        "smtp_from_name": _resolve_value(payload, "smtp_from_name", _db_value(setting, "smtp_from_name"), env_smtp["from_name"]),
        "sms_webhook_url": _resolve_value(payload, "sms_webhook_url", _db_value(setting, "sms_webhook_url"), None),
        "sms_webhook_token": _resolve_value(payload, "sms_webhook_token", _db_value(setting, "sms_webhook_token"), None, True),
        "whatsapp_webhook_url": _resolve_value(payload, "whatsapp_webhook_url", _db_value(setting, "whatsapp_webhook_url"), None),
        "whatsapp_webhook_token": _resolve_value(payload, "whatsapp_webhook_token", _db_value(setting, "whatsapp_webhook_token"), None, True),
    }
