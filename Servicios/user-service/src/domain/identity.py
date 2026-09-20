"""Modelo de identidad de negocio: usuarios, roles y asignaciones.

El aislamiento multi-tenant se sostiene en tres capas independientes:

1. El edge inyecta `X-Tenant-Id`; el `tenant_id` **nunca** llega en el cuerpo de
   la peticion (ADR-003).
2. El repositorio filtra por `tenant_id` de forma no opcional.
3. `src/models.py` declara los constraints que lo impiden en la base de datos.

`users.auth_user_id` es un UUID plano: las credenciales las posee `auth-service`
y no hay clave foranea entre servicios.
"""

# Anotaciones diferidas: dentro de estas clases el metodo `list` ensombrece al
# builtin, y `-> list[str]` fallaria al evaluarse en tiempo de ejecucion.
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class UserStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class InactiveUserError(Exception):
    """El usuario existe pero no esta activo.

    El endpoint interno lo traduce a 403 porque existe, pero no puede operar
    (ver ADR-004).
    """


@dataclass(slots=True)
class User:
    id: UUID
    tenant_id: UUID
    auth_user_id: UUID
    name: str
    email: str
    status: UserStatus
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class Role:
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    created_at: datetime


@dataclass(slots=True)
class Authorization:
    """Contexto que el edge inyecta como headers (contrato ADR-004)."""

    user_id: UUID
    tenant_id: UUID
    roles: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)


class UserRepository(Protocol):
    async def create(self, user: User) -> User: ...

    async def get_by_id(self, tenant_id: UUID, user_id: UUID) -> User | None: ...

    async def get_by_email(self, tenant_id: UUID, email: str) -> User | None: ...

    async def get_by_auth_user_id(self, auth_user_id: UUID) -> User | None: ...

    async def list(
        self, tenant_id: UUID, limit: int, offset: int
    ) -> tuple[list[User], int]: ...

    async def update(self, user: User) -> User: ...

    async def assign_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> None: ...

    async def remove_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> bool: ...

    async def list_role_names(self, tenant_id: UUID, user_id: UUID) -> list[str]: ...

    async def list_permission_codes(
        self, tenant_id: UUID, user_id: UUID
    ) -> list[str]: ...


class RoleRepository(Protocol):
    async def create(self, role: Role) -> Role: ...

    async def get_by_id(self, tenant_id: UUID, role_id: UUID) -> Role | None: ...

    async def get_by_name(self, tenant_id: UUID, name: str) -> Role | None: ...

    async def list(
        self, tenant_id: UUID, limit: int, offset: int
    ) -> tuple[list[Role], int]: ...

    async def update(self, role: Role) -> Role: ...
