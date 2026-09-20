"""Persistencia de identidad de negocio.

**Toda** consulta filtra por `tenant_id`. No hay ningun `select` sobre `users`,
`roles` o `user_roles` sin ese filtro, ni acceso a tablas de otro servicio.
"""

# El metodo `list` del repositorio ensombrece al builtin dentro del cuerpo de la
# clase, asi que las anotaciones se evaluan de forma diferida.
from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain import Role, User, UserStatus
from src.models import (
    PermissionModel,
    RoleModel,
    RolePermissionModel,
    UserModel,
    UserRoleModel,
)


def to_user(model: UserModel) -> User:
    return User(
        id=model.id,
        tenant_id=model.tenant_id,
        auth_user_id=model.auth_user_id,
        name=model.name,
        email=model.email,
        status=UserStatus(model.status),
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def to_role(model: RoleModel) -> Role:
    return Role(
        id=model.id,
        tenant_id=model.tenant_id,
        name=model.name,
        description=model.description,
        created_at=model.created_at,
    )


class SqlAlchemyUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, user: User) -> User:
        model = UserModel(
            id=user.id,
            tenant_id=user.tenant_id,
            auth_user_id=user.auth_user_id,
            name=user.name,
            email=user.email,
            status=user.status.value,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
        self.session.add(model)
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("user already exists in this tenant") from error
        return to_user(model)

    async def get_by_id(self, tenant_id: UUID, user_id: UUID) -> User | None:
        result = await self.session.execute(
            select(UserModel).where(
                UserModel.tenant_id == tenant_id, UserModel.id == user_id
            )
        )
        model = result.scalar_one_or_none()
        return to_user(model) if model else None

    async def get_by_email(self, tenant_id: UUID, email: str) -> User | None:
        result = await self.session.execute(
            select(UserModel).where(
                UserModel.tenant_id == tenant_id, UserModel.email == email
            )
        )
        model = result.scalar_one_or_none()
        return to_user(model) if model else None

    async def get_by_auth_user_id(self, auth_user_id: UUID) -> User | None:
        result = await self.session.execute(
            select(UserModel).where(UserModel.auth_user_id == auth_user_id)
        )
        model = result.scalar_one_or_none()
        return to_user(model) if model else None

    async def list(
        self, tenant_id: UUID, limit: int, offset: int
    ) -> tuple[list[User], int]:
        rows = await self.session.execute(
            select(UserModel)
            .where(UserModel.tenant_id == tenant_id)
            .order_by(UserModel.created_at, UserModel.id)
            .limit(limit)
            .offset(offset)
        )
        count = await self.session.scalar(
            select(func.count())
            .select_from(UserModel)
            .where(UserModel.tenant_id == tenant_id)
        )
        return [to_user(model) for model in rows.scalars()], int(count or 0)

    async def update(self, user: User) -> User:
        model = await self.session.get(UserModel, user.id)
        if model is None or model.tenant_id != user.tenant_id:
            raise LookupError("user not found")
        model.name = user.name
        model.email = user.email
        model.status = user.status.value
        model.updated_at = user.updated_at
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("email already exists in this tenant") from error
        return to_user(model)

    async def assign_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> None:
        # `tenant_id` en la fila es lo que hace que las FK compuestas de
        # `user_roles` impidan mezclar un usuario con un rol de otro tenant.
        self.session.add(
            UserRoleModel(
                id=uuid4(), tenant_id=tenant_id, user_id=user_id, role_id=role_id
            )
        )
        try:
            await self.session.commit()
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("role already assigned to this user") from error

    async def remove_role(
        self, tenant_id: UUID, user_id: UUID, role_id: UUID
    ) -> bool:
        result = await self.session.execute(
            delete(UserRoleModel).where(
                UserRoleModel.tenant_id == tenant_id,
                UserRoleModel.user_id == user_id,
                UserRoleModel.role_id == role_id,
            )
        )
        await self.session.commit()
        return bool(result.rowcount)

    async def list_role_names(self, tenant_id: UUID, user_id: UUID) -> list[str]:
        rows = await self.session.execute(
            select(RoleModel.name)
            .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
            .where(
                UserRoleModel.tenant_id == tenant_id,
                UserRoleModel.user_id == user_id,
            )
            .order_by(RoleModel.name)
        )
        return list(rows.scalars())

    async def list_permission_codes(
        self, tenant_id: UUID, user_id: UUID
    ) -> list[str]:
        rows = await self.session.execute(
            select(PermissionModel.code)
            .join(
                RolePermissionModel,
                RolePermissionModel.permission_id == PermissionModel.id,
            )
            .join(RoleModel, RoleModel.id == RolePermissionModel.role_id)
            .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
            .where(
                UserRoleModel.tenant_id == tenant_id,
                UserRoleModel.user_id == user_id,
            )
            .distinct()
            .order_by(PermissionModel.code)
        )
        return list(rows.scalars())


class SqlAlchemyRoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, role: Role) -> Role:
        model = RoleModel(
            id=role.id,
            tenant_id=role.tenant_id,
            name=role.name,
            description=role.description,
            created_at=role.created_at,
        )
        self.session.add(model)
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("role name already exists in this tenant") from error
        return to_role(model)

    async def get_by_id(self, tenant_id: UUID, role_id: UUID) -> Role | None:
        result = await self.session.execute(
            select(RoleModel).where(
                RoleModel.tenant_id == tenant_id, RoleModel.id == role_id
            )
        )
        model = result.scalar_one_or_none()
        return to_role(model) if model else None

    async def get_by_name(self, tenant_id: UUID, name: str) -> Role | None:
        result = await self.session.execute(
            select(RoleModel).where(
                RoleModel.tenant_id == tenant_id, RoleModel.name == name
            )
        )
        model = result.scalar_one_or_none()
        return to_role(model) if model else None

    async def list(
        self, tenant_id: UUID, limit: int, offset: int
    ) -> tuple[list[Role], int]:
        rows = await self.session.execute(
            select(RoleModel)
            .where(RoleModel.tenant_id == tenant_id)
            .order_by(RoleModel.name, RoleModel.id)
            .limit(limit)
            .offset(offset)
        )
        count = await self.session.scalar(
            select(func.count())
            .select_from(RoleModel)
            .where(RoleModel.tenant_id == tenant_id)
        )
        return [to_role(model) for model in rows.scalars()], int(count or 0)

    async def update(self, role: Role) -> Role:
        model = await self.session.get(RoleModel, role.id)
        if model is None or model.tenant_id != role.tenant_id:
            raise LookupError("role not found")
        model.name = role.name
        model.description = role.description
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("role name already exists in this tenant") from error
        return to_role(model)
