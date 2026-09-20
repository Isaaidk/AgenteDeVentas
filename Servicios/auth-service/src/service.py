from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import AuthUserModel, RefreshTokenModel
from src.schemas import LoginRequest, RegisterRequest, TokenResponse
from src.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from src.settings import settings


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def register(self, payload: RegisterRequest) -> TokenResponse:
        user = AuthUserModel(email=payload.email.lower(), password_hash=hash_password(payload.password))
        self.session.add(user)
        try:
            await self.session.flush()
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("email already registered") from error
        await self.session.commit()
        await self.session.refresh(user)
        return await self._issue_tokens(user)

    async def login(self, payload: LoginRequest) -> TokenResponse:
        result = await self.session.execute(select(AuthUserModel).where(AuthUserModel.email == payload.email.lower()))
        user = result.scalar_one_or_none()
        if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
            raise LookupError("invalid credentials")
        return await self._issue_tokens(user)

    async def refresh(self, token: str) -> TokenResponse:
        result = await self.session.execute(select(RefreshTokenModel).where(RefreshTokenModel.token_hash == hash_refresh_token(token)))
        stored = result.scalar_one_or_none()
        if stored is None or stored.revoked_at is not None:
            raise LookupError("invalid refresh token")
        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise LookupError("invalid refresh token")
        stored.revoked_at = datetime.now(timezone.utc)
        user = await self.session.get(AuthUserModel, stored.user_id)
        if user is None or not user.is_active:
            raise LookupError("inactive user")
        await self.session.commit()
        return await self._issue_tokens(user)

    async def logout(self, token: str) -> None:
        result = await self.session.execute(select(RefreshTokenModel).where(RefreshTokenModel.token_hash == hash_refresh_token(token)))
        stored = result.scalar_one_or_none()
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()

    async def _issue_tokens(self, user: AuthUserModel) -> TokenResponse:
        refresh_token = create_refresh_token()
        stored = RefreshTokenModel(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
        )
        self.session.add(stored)
        await self.session.commit()
        return TokenResponse(access_token=create_access_token(user.id), refresh_token=refresh_token, user_id=user.id)