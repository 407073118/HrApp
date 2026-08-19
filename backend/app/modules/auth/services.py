"""认证与用户服务。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Never
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.engine import Dialect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import Select

from app.core.config import Settings
from app.core.errors import AppError
from app.db.base import utc_now
from app.modules.auth.models import Permission, RefreshToken, Role, User
from app.modules.auth.schemas import SessionTokens, UserCreate, UserListResponse, UserRead
from app.modules.auth.security import PasswordManager, TokenManager


def _user_load_options() -> tuple[Any, ...]:
    """统一用户查询预加载策略，避免权限检查期间发生N+1查询。"""
    return (
        selectinload(User.roles).selectinload(Role.permissions),
        selectinload(User.permissions),
    )


def _ensure_utc(value: datetime) -> datetime:
    """兼容SQLite返回无时区时间的情况，统一按UTC解释。"""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _is_unique_conflict(exc: IntegrityError) -> bool:
    """兼容 SQLite / PostgreSQL 的唯一约束错误特征。"""
    error_message = str(exc.orig).lower()
    return "unique" in error_message or "duplicate key" in error_message


async def _commit_with_unique_conflict_translation(
    session: AsyncSession,
    *,
    code: str,
    message: str,
) -> None:
    """把底层唯一约束冲突转换为稳定领域错误，并回滚坏事务。"""
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if _is_unique_conflict(exc):
            raise AppError(code=code, message=message, status_code=409) from exc
        raise


async def _flush_with_unique_conflict_translation(
    session: AsyncSession,
    *,
    code: str,
    message: str,
) -> None:
    """对需要提前拿到主键的写入，也做统一唯一冲突翻译。"""
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if _is_unique_conflict(exc):
            raise AppError(code=code, message=message, status_code=409) from exc
        raise


class UserService:
    """内部用户管理服务，不暴露公开注册。"""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        password_manager: PasswordManager | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._password_manager = password_manager or PasswordManager()

    async def create_user(self, data: UserCreate) -> UserRead:
        """创建内部用户，并按需自动补齐角色和权限记录。"""
        existing_user = await self._session.scalar(
            select(User).where(User.username == data.username)
        )
        if existing_user is not None:
            raise AppError(
                code="AUTH_USERNAME_ALREADY_EXISTS",
                message="用户名已存在",
                status_code=409,
            )

        roles = await self._resolve_roles(data.role_names)
        direct_permissions = await self._resolve_permissions(data.permissions)
        user = User(
            username=data.username,
            full_name=data.full_name,
            password_hash=self._password_manager.hash_password(data.password),
            clearance_level=data.clearance_level,
            is_active=True,
            roles=roles,
            permissions=direct_permissions,
        )
        self._session.add(user)
        await _commit_with_unique_conflict_translation(
            self._session,
            code="AUTH_USERNAME_ALREADY_EXISTS",
            message="用户名已存在",
        )
        hydrated_user = await self.get_user_by_id(user.id)
        if hydrated_user is None:
            raise RuntimeError("用户创建成功后无法重新读取")
        return self._serialize_user(hydrated_user)

    async def disable_user(self, user_id: UUID) -> UserRead:
        """禁用用户，并撤销其所有尚未失效的刷新令牌。"""
        user = await self.get_user_by_id(user_id)
        if user is None:
            raise AppError(code="AUTH_USER_NOT_FOUND", message="用户不存在", status_code=404)

        user.is_active = False
        now = utc_now()
        for token in user.refresh_tokens:
            if token.revoked_at is None:
                token.revoked_at = now

        await self._session.commit()
        refreshed_user = await self.get_user_by_id(user_id)
        if refreshed_user is None:
            raise RuntimeError("用户禁用后无法重新读取")
        return self._serialize_user(refreshed_user)

    async def set_user_active(self, user_id: UUID, *, is_active: bool) -> UserRead:
        """启用或停用用户，停用时同步撤销所有刷新令牌。"""
        if not is_active:
            return await self.disable_user(user_id)
        user = await self.get_user_by_id(user_id)
        if user is None:
            raise AppError(code="AUTH_USER_NOT_FOUND", message="用户不存在", status_code=404)
        user.is_active = True
        await self._session.commit()
        refreshed_user = await self.get_user_by_id(user_id)
        if refreshed_user is None:
            raise RuntimeError("用户启用后无法重新读取")
        return self._serialize_user(refreshed_user)

    async def list_users(self, *, page: int = 1, page_size: int = 50) -> UserListResponse:
        """按用户名稳定排序并分页返回内部账号。"""
        total = int((await self._session.scalar(select(func.count()).select_from(User))) or 0)
        rows = list(
            (
                await self._session.scalars(
                    select(User)
                    .options(*_user_load_options())
                    .order_by(User.username.asc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
        )
        return UserListResponse(
            items=[self._serialize_user(user) for user in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_user_by_id(self, user_id: UUID) -> User | None:
        """按主键获取完整用户对象。"""
        result: User | None = await self._session.scalar(
            select(User)
            .options(*_user_load_options(), selectinload(User.refresh_tokens))
            .where(User.id == user_id)
        )
        return result

    async def get_user_by_username(self, username: str) -> User | None:
        """按用户名获取完整用户对象。"""
        result: User | None = await self._session.scalar(
            select(User)
            .options(*_user_load_options(), selectinload(User.refresh_tokens))
            .where(User.username == username)
        )
        return result

    def _serialize_user(self, user: User) -> UserRead:
        """把ORM实体转换为外部稳定响应结构。"""
        return UserRead(
            id=user.id,
            username=user.username,
            full_name=user.full_name,
            clearance_level=user.clearance_level,
            is_active=user.is_active,
            roles=sorted(role.name for role in user.roles),
            permissions=sorted(self.collect_permission_names(user)),
        )

    def collect_permission_names(self, user: User) -> set[str]:
        """汇总用户直接权限和角色权限。"""
        permission_names = {permission.name for permission in user.permissions}
        for role in user.roles:
            permission_names.update(permission.name for permission in role.permissions)
        return permission_names

    async def _resolve_roles(self, role_names: list[str]) -> list[Role]:
        """获取或创建角色实体。"""
        if not role_names:
            return []

        roles = list(
            (await self._session.scalars(select(Role).where(Role.name.in_(role_names)))).all()
        )
        existing_names = {role.name for role in roles}
        for role_name in role_names:
            if role_name not in existing_names:
                role = Role(name=role_name)
                self._session.add(role)
                roles.append(role)
        await self._session.flush()
        return roles

    async def _resolve_permissions(self, permission_names: list[str]) -> list[Permission]:
        """获取或创建权限实体。"""
        if not permission_names:
            return []

        permissions = list(
            (
                await self._session.scalars(
                    select(Permission).where(Permission.name.in_(permission_names))
                )
            ).all()
        )
        existing_names = {permission.name for permission in permissions}
        for permission_name in permission_names:
            if permission_name not in existing_names:
                permission = Permission(name=permission_name)
                self._session.add(permission)
                permissions.append(permission)
        await self._session.flush()
        return permissions


class AuthService:
    """登录、令牌签发、刷新和注销服务。"""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        password_manager: PasswordManager | None = None,
        token_manager: TokenManager | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._password_manager = password_manager or PasswordManager()
        self._token_manager = token_manager or TokenManager(settings)
        self._user_service = UserService(
            session=session,
            settings=settings,
            password_manager=self._password_manager,
        )

    async def authenticate(self, *, username: str, password: str) -> SessionTokens:
        """验证用户名和密码，并在成功后签发新会话。"""
        user = await self._user_service.get_user_by_username(username)
        if user is None:
            self._password_manager.verify_password_against_dummy_hash(password)
            self._raise_invalid_credentials()

        if not user.is_active:
            raise AppError(
                code="AUTH_USER_DISABLED",
                message="当前用户已被禁用",
                status_code=403,
            )

        verified, upgraded_hash = self._password_manager.verify_password(
            password,
            user.password_hash,
        )
        if not verified:
            self._raise_invalid_credentials()
        if upgraded_hash is not None:
            user.password_hash = upgraded_hash

        user.last_login_at = utc_now()
        await self._session.flush()
        tokens = await self._issue_session_tokens(user)
        await self._session.commit()
        return tokens

    async def refresh_session(self, refresh_token: str) -> SessionTokens:
        """校验刷新令牌并轮换成新令牌。"""
        stored_token = await self._get_refresh_token_record(
            refresh_token,
            detect_reuse=True,
        )
        user = await self._user_service.get_user_by_id(stored_token.user_id)
        if user is None:
            raise AppError(
                code="AUTH_USER_NOT_FOUND",
                message="令牌关联用户不存在",
                status_code=401,
            )
        if not user.is_active:
            raise AppError(
                code="AUTH_USER_DISABLED",
                message="当前用户已被禁用",
                status_code=403,
            )

        stored_token.revoked_at = utc_now()
        tokens = await self._issue_session_tokens(user, rotated_from=stored_token)
        await self._session.commit()
        return tokens

    async def revoke_refresh_token(self, *, refresh_token: str, user_id: UUID) -> None:
        """撤销当前用户持有的刷新令牌。"""
        stored_token = await self._get_refresh_token_record(refresh_token)
        if stored_token.user_id != user_id:
            raise AppError(
                code="AUTH_REFRESH_TOKEN_OWNERSHIP_MISMATCH",
                message="刷新令牌不属于当前用户",
                status_code=403,
            )
        stored_token.revoked_at = utc_now()
        await self._session.commit()

    async def get_current_user_snapshot(self, user_id: UUID) -> UserRead:
        """返回当前用户的最新资料和有效权限。"""
        user = await self._user_service.get_user_by_id(user_id)
        if user is None:
            raise AppError(code="AUTH_USER_NOT_FOUND", message="用户不存在", status_code=404)
        if not user.is_active:
            raise AppError(
                code="AUTH_USER_DISABLED",
                message="当前用户已被禁用",
                status_code=403,
            )
        return self._user_service._serialize_user(user)

    async def load_active_user(self, user_id: UUID) -> User:
        """给鉴权依赖使用，确保读取到启用用户。"""
        user = await self._user_service.get_user_by_id(user_id)
        if user is None:
            raise AppError(
                code="AUTH_USER_NOT_FOUND",
                message="访问令牌对应用户不存在",
                status_code=401,
            )
        if not user.is_active:
            raise AppError(
                code="AUTH_USER_DISABLED",
                message="当前用户已被禁用",
                status_code=403,
            )
        return user

    def collect_permission_names(self, user: User) -> set[str]:
        """代理用户权限汇总，保持服务边界清晰。"""
        return self._user_service.collect_permission_names(user)

    async def _issue_session_tokens(
        self,
        user: User,
        *,
        rotated_from: RefreshToken | None = None,
    ) -> SessionTokens:
        """为用户签发新的访问令牌和刷新令牌。"""
        access_token_bundle = self._token_manager.create_access_token(user.id)
        refresh_token = self._token_manager.generate_refresh_token()
        refresh_record = RefreshToken(
            user_id=user.id,
            token_hash=self._token_manager.hash_refresh_token(refresh_token),
            expires_at=utc_now() + self._refresh_token_lifetime(),
            rotated_from_id=rotated_from.id if rotated_from is not None else None,
        )
        self._session.add(refresh_record)
        await _flush_with_unique_conflict_translation(
            self._session,
            code="AUTH_REFRESH_TOKEN_CONFLICT",
            message="刷新令牌签发冲突，请重试",
        )
        return SessionTokens(
            access_token=access_token_bundle.token,
            refresh_token=refresh_token,
            expires_in=access_token_bundle.expires_in,
            user=self._user_service._serialize_user(user),
        )

    async def _get_refresh_token_record(
        self,
        refresh_token: str,
        *,
        detect_reuse: bool = False,
    ) -> RefreshToken:
        """校验刷新令牌的哈希是否存在，并检查撤销与过期状态。"""
        token_hash = self._token_manager.hash_refresh_token(refresh_token)
        stored_token = await self._session.scalar(
            self._build_refresh_token_lookup_statement(token_hash)
        )
        if stored_token is None:
            raise AppError(
                code="AUTH_INVALID_REFRESH_TOKEN",
                message="刷新令牌无效",
                status_code=401,
            )

        now = utc_now()
        if stored_token.revoked_at is not None:
            if detect_reuse:
                await self._revoke_other_active_refresh_tokens(
                    user_id=stored_token.user_id,
                    except_token_ids={stored_token.id},
                )
                await self._session.commit()
            raise AppError(
                code="AUTH_REFRESH_TOKEN_REVOKED",
                message="刷新令牌已撤销",
                status_code=401,
            )
        if _ensure_utc(stored_token.expires_at) <= now:
            stored_token.revoked_at = now
            await self._session.commit()
            raise AppError(
                code="AUTH_REFRESH_TOKEN_EXPIRED",
                message="刷新令牌已过期",
                status_code=401,
            )
        return stored_token

    def _build_refresh_token_lookup_statement(
        self,
        token_hash: str,
    ) -> Select[tuple[RefreshToken]]:
        """按数据库方言构造刷新令牌查询，PostgreSQL 下追加行锁。"""
        statement = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        if self._current_dialect().name == "postgresql":
            # 刷新令牌轮换是单次消费语义，PostgreSQL 需要行锁避免并发双花。
            statement = statement.with_for_update()
        return statement

    def decode_access_token(self, access_token: str) -> UUID:
        """把JWT访问令牌解析成用户ID。"""
        claims = self._token_manager.decode_access_token(access_token)
        try:
            return UUID(claims.sub)
        except ValueError as exc:
            raise AppError(
                code="AUTH_INVALID_ACCESS_TOKEN",
                message="访问令牌主体格式不正确",
                status_code=401,
            ) from exc

    def _refresh_token_lifetime(self) -> timedelta:
        """计算刷新令牌有效期。"""
        return timedelta(days=self._settings.refresh_token_days)

    def _current_dialect(self) -> Dialect:
        """返回当前会话绑定的数据库方言。"""
        bind = self._session.get_bind()
        return bind.dialect

    async def _revoke_other_active_refresh_tokens(
        self,
        *,
        user_id: UUID,
        except_token_ids: set[UUID],
    ) -> None:
        """检测到刷新令牌重放后，撤销该用户剩余活跃刷新令牌。"""
        active_tokens = (
            await self._session.scalars(
                select(RefreshToken).where(
                    RefreshToken.user_id == user_id,
                    RefreshToken.revoked_at.is_(None),
                )
            )
        ).all()
        now = utc_now()
        for active_token in active_tokens:
            if active_token.id not in except_token_ids:
                active_token.revoked_at = now

    def _raise_invalid_credentials(self) -> Never:
        """统一错误密码和不存在用户的返回，避免用户名枚举。"""
        raise AppError(
            code="AUTH_INVALID_CREDENTIALS",
            message="用户名或密码错误",
            status_code=401,
        )
