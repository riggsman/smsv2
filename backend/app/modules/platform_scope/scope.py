"""Tenant scope for platform administrators.

A platform administrator works either platform-wide or inside one tenant's scope.
The browser sends the selected tenant in the ``X-Tenant-Scope`` header.

Rules, checked before every platform write (see ``enforce_platform_scope``):

* Tenant routes (they change one institution) need the scope, and the scope must
  be the institution being changed: ``TENANT_SCOPE_REQUIRED`` /
  ``TENANT_SCOPE_MISMATCH``. Their endpoints record the change against the tenant.
* Personal routes (own notifications) and scope management are always allowed.
* Every other platform write is platform-wide and is refused while a tenant is
  selected: ``TENANT_SCOPE_ACTIVE``. Platform-wide changes are never recorded
  against a tenant.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.db.models.identity import InstitutionMembership, School
from app.modules.access.service import record_authorization_audit

HEADER = "X-Tenant-Scope"
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
PLATFORM_PREFIXES = ("/api/v1/platform/", "/api/v1/platform-settings", "/api/v1/schools")
# Backups copy the whole database and change no tenant or platform setting, so
# they are allowed whatever institution is selected.
ALWAYS_ALLOWED_PREFIXES = (
    "/api/v1/platform/notifications",
    "/api/v1/platform/scope/enter",
    "/api/v1/platform/scope/exit",
    "/api/v1/platform/backups",
)

Resolver = Callable[[AsyncSession, dict[str, Any], Optional[School]], Awaitable[Optional[int]]]


def _scope_error(status: int, code: str, message: str, **details: Any) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, "details": details or None})


# --- Which institution a tenant route changes -----------------------------------------


async def _path_school(db, params, scope):
    try:
        return int(params["school_id"])
    except (KeyError, TypeError, ValueError):
        return None


async def _membership_school(db, params, scope):
    membership = await db.get(InstitutionMembership, int(params["membership_id"]))
    return membership.school_id if membership else None


async def _subscription_school(db, params, scope):
    from app.db.models.subscriptions import TenantSubscription

    row = await db.get(TenantSubscription, int(params["subscription_id"]))
    return row.school_id if row else None


async def _payment_school(db, params, scope):
    from app.db.models.fees import Payment

    row = await db.get(Payment, int(params["payment_id"]))
    return row.school_id if row else None


async def _selected_school(db, params, scope):
    return scope.id if scope else None


TENANT_ROUTES: dict[tuple[str, str], Resolver] = {
    ("PATCH", "/api/v1/platform/institutions/{school_id}"): _path_school,
    ("PUT", "/api/v1/platform/institutions/{school_id}/features/{feature_code}"): _path_school,
    ("PUT", "/api/v1/platform/branding/schools/{school_id}/logo"): _path_school,
    ("DELETE", "/api/v1/platform/branding/schools/{school_id}/logo"): _path_school,
    ("PUT", "/api/v1/platform/numbering/schools/{school_id}/institution-code"): _path_school,
    ("PUT", "/api/v1/platform/memberships/{membership_id}/overrides"): _membership_school,
    ("PUT", "/api/v1/platform/memberships/{membership_id}/scopes"): _membership_school,
    ("PATCH", "/api/v1/platform/subscriptions/{subscription_id}"): _subscription_school,
    ("POST", "/api/v1/platform/subscriptions/payments/{payment_id}/confirm"): _payment_school,
    ("POST", "/api/v1/platform/subscriptions/payments/{payment_id}/fail"): _payment_school,
    ("PUT", "/api/v1/platform/scope/features/{feature_id}"): _selected_school,
    ("PATCH", "/api/v1/schools/{school_id}"): _path_school,
    ("PATCH", "/api/v1/schools/{school_id}/activate"): _path_school,
    ("PATCH", "/api/v1/schools/{school_id}/deactivate"): _path_school,
    ("DELETE", "/api/v1/schools/{school_id}"): _path_school,
}


def route_path(request: Request) -> Optional[str]:
    """The route template of the request, e.g. /api/v1/platform/institutions/{school_id}.

    Rebuilt from the path and its parameters: included routers keep only their own
    relative path on the matched route object.
    """
    params = {str(value): name for name, value in (request.path_params or {}).items()}
    segments = (request.scope.get("path") or request.url.path).split("/")
    return "/".join("{" + params[segment] + "}" if segment in params else segment for segment in segments)


def _caller(request: Request) -> Optional[dict[str, Any]]:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    try:
        return decode_token(header[7:].strip())
    except Exception:
        return None


def _is_platform_admin(claims: Optional[dict[str, Any]]) -> bool:
    return bool(claims) and claims.get("user_type") == "PLATFORM" and claims.get("role") == "SUPER_ADMIN"


async def read_scope(request: Request, db: AsyncSession) -> Optional[School]:
    """The selected tenant, or None when the request is platform-wide."""
    raw = (request.headers.get(HEADER) or "").strip()
    if not raw:
        return None
    try:
        school_id = int(raw)
    except ValueError:
        raise _scope_error(422, "TENANT_SCOPE_INVALID", "The selected tenant is not valid")
    school = await db.get(School, school_id)
    if school is None:
        raise _scope_error(404, "TENANT_SCOPE_NOT_FOUND", "The selected tenant no longer exists")
    return school


async def enforce_platform_scope(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    """App-wide dependency; does nothing outside platform writes by platform admins."""
    request.state.platform_scope = None
    if request.method not in WRITE_METHODS:
        return
    path = route_path(request)
    if not path or not path.startswith(PLATFORM_PREFIXES):
        return
    if not _is_platform_admin(_caller(request)):
        return  # the endpoint itself refuses non-admins
    if path.startswith(ALWAYS_ALLOWED_PREFIXES):
        return

    scope = await read_scope(request, db)
    resolver = TENANT_ROUTES.get((request.method, path))
    if resolver is None:
        if scope is not None:
            raise _scope_error(
                409,
                "TENANT_SCOPE_ACTIVE",
                f"Leave the {scope.name} scope to change platform-wide settings.",
                school_id=scope.id,
            )
        return

    target = await resolver(db, dict(request.path_params), scope)
    if target is None:
        return  # unknown record: the endpoint answers 404
    if scope is None:
        raise _scope_error(
            409,
            "TENANT_SCOPE_REQUIRED",
            "Select the institution before changing it.",
            school_id=target,
        )
    if scope.id != target:
        raise _scope_error(
            409,
            "TENANT_SCOPE_MISMATCH",
            f"This change belongs to another institution; you are working in {scope.name}.",
            school_id=target,
            scope_school_id=scope.id,
        )
    request.state.platform_scope = scope


# --- Recording ---------------------------------------------------------------------------


async def record_tenant_change(
    db: AsyncSession,
    *,
    actor_id: Optional[int],
    school_id: int,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    previous: Optional[dict[str, Any]] = None,
    new: Optional[dict[str, Any]] = None,
    reason: Optional[str] = None,
) -> None:
    """Log a platform administrator's change against the tenant it affected."""
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        school_id=school_id,
        previous_value=jsonable_encoder(previous) if previous is not None else None,
        new_value={**(jsonable_encoder(new) if new else {}), "by_platform": True},
        reason=reason,
    )


def changed_fields(before: dict[str, Any], after: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Only the keys whose value changed, as (previous, new)."""
    keys = [key for key in after if before.get(key) != after.get(key)]
    return {key: before.get(key) for key in keys}, {key: after.get(key) for key in keys}
