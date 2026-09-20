"""Casos de uso de identidad de negocio.

Sin acceso a base de datos: el repositorio encapsula la persistencia y el
`tenant_id` entra siempre como parametro explicito, nunca desde el cuerpo de la
peticion (ADR-003).
"""

# Mismo motivo que en `domain` y `infrastructure`: el metodo `list` de los
# servicios ensombrece al builtin en las anotaciones posteriores.
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain import (
    Authorization,
    InactiveUserError,
    Role,
    RoleRepository,
    User,
    UserRepository,
    UserStatus,
)
from src.schemas import RoleCreate, RoleUpdate, UserCreate, UserUpdate


def now() -> datetime:
    return datetime.now(timezone.utc)


class RoleService:
    def __init__(self, repository: RoleRepository) -> None:
        self.repository = repository

    async def create(self, tenant_id: UUID, payload: RoleCreate) -> Role:
        if await self.repository.get_by_name(tenant_id, payload.name):
            raise ValueError("role name already exists in this tenant")
        role = Role(
            id=uuid4(),
            tenant_id=tenant_id,
            name=payload.name,
            description=payload.description,
            created_at=now(),
        )
        return await self.repository.create(role)

    async def get(self, tenant_id: UUID, role_id: UUID) -> Role:
        role = await self.repository.get_by_id(tenant_id, role_id)
        if role is None:
            raise LookupError("role not found")
        return role

    async def list(
        self, tenant_id: UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[Role], int]:
        return await self.repository.list(tenant_id, limit=limit, offset=offset)

    async def update(
        self, tenant_id: UUID, role_id: UUID, payload: RoleUpdate
    ) -> Role:
        role = await self.get(tenant_id, role_id)
        changes = payload.model_dump(exclude_unset=True)
        new_name = changes.get("name")
        if new_name and new_name != role.name:
            existing = await self.repository.get_by_name(tenant_id, new_name)
            if existing and existing.id != role.id:
                raise ValueError("role name already exists in this tenant")
        for field, value in changes.items():
            setattr(role, field, value)
        return await self.repository.update(role)


class UserService:
    def __init__(
        self, repository: UserRepository, role_repository: RoleRepository
    ) -> None:
        self.repository = repository
        self.role_repository = role_repository

    async def create(self, tenant_id: UUID, payload: UserCreate) -> User:
        if await self.repository.get_by_email(tenant_id, payload.email):
            raise ValueError("email already exists in this tenant")
        # `UNIQUE (auth_user_id)` es global: un usuario pertenece a un solo negocio.
        if await self.repository.get_by_auth_user_id(payload.auth_user_id):
            raise ValueError("auth user already belongs to a tenant")
        moment = now()
        user = User(
            id=uuid4(),
            tenant_id=tenant_id,
            auth_user_id=payload.auth_user_id,
            name=payload.name,
            email=payload.email,
            status=UserStatus.ACTIVE,
            created_at=moment,
            updated_at=moment,
        )
        return await self.repository.create(user)

    async def get(self, tenant_id: UUID, user_id: UUID) -> User:
        user = await self.repository.get_by_id(tenant_id, user_id)
        if user is None:
            raise LookupError("user not found")
        return user

    async def list(
        self, tenant_id: UUID, limit: int = 50, offset: int = 0
    ) -> tuple[list[User], int]:
        return await self.repository.list(tenant_id, limit=limit, offset=offset)

    async def update(
        self, tenant_id: UUID, user_id: UUID, payload: UserUpdate
    ) -> User:
        user = await self.get(tenant_id, user_id)
        changes = payload.model_dump(exclude_unset=True)
        new_email = changes.get("email")
        if new_email and new_email != user.email:
            existing = await self.repository.get_by_email(tenant_id, new_email)
            if existing and existing.id != user.id:
                raise ValueError("email already exists in this tenant")
        for field, value in changes.items():
            setattr(user, field, value)
        user.updated_at = now()
        return await self.repository.update(user)

    async def deactivate(self, tenant_id: UUID, user_id: UUID) -> User:
        user = await self.get(tenant_id, user_id)
        user.status = UserStatus.INACTIVE
        user.updated_at = now()
        return await self.repository.update(user)

    async def assign_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> Role:
        user = await self.get(tenant_id, user_id)
        role = await self.role_repository.get_by_id(tenant_id, role_id)
        if role is None:
            # Un rol de otro tenant es indistinguible de uno inexistente: 404.
            raise LookupError("role not found")
        await self.repository.assign_role(tenant_id, user.id, role.id)
        return role

    async def remove_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> None:
        user = await self.get(tenant_id, user_id)
        if not await self.repository.remove_role(tenant_id, user.id, role_id):
            raise LookupError("role assignment not found")

    async def resolve_authorization(self, auth_user_id: UUID) -> Authorization:
        """Resuelve el contexto del edge a partir del `sub` del token (ADR-004)."""
        user = await self.repository.get_by_auth_user_id(auth_user_id)
        if user is None:
            raise LookupError("no business user for this auth user")
        if user.status is not UserStatus.ACTIVE:
            raise InactiveUserError("user is not active")
        return Authorization(
            user_id=user.id,
            tenant_id=user.tenant_id,
            roles=await self.repository.list_role_names(user.tenant_id, user.id),
            permissions=await self.repository.list_permission_codes(
                user.tenant_id, user.id
            ),
        )
