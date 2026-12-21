from typing import Sequence, Optional
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User, UserRole
from app.core.security import hash_password, verify_password

MIN_PASSWORD_LENGTH = 12


class UserServiceException(Exception):
    pass

class UserService:
    @staticmethod
    async def get_by_id(session: AsyncSession, user_id: int) -> Optional[User]:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    @staticmethod
    async def get_by_email(session: AsyncSession, email: str) -> Optional[User]:
        normalized_email = email.strip().lower()
        result = await session.execute(select(User).where(User.email == normalized_email))
        return result.scalars().first()

    @staticmethod
    async def authenticate(session: AsyncSession, email: str, password: str) -> Optional[User]:
        user = await UserService.get_by_email(session, email)
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    @staticmethod
    async def list_all(session: AsyncSession) -> Sequence[User]:
        result = await session.execute(select(User).order_by(User.id.asc()))
        return result.scalars().all()

    @staticmethod
    async def list_active(session: AsyncSession) -> Sequence[User]:
        result = await session.execute(select(User).where(User.is_active == True).order_by(User.name.asc()))
        return result.scalars().all()

    @staticmethod
    async def count_active_admins(session: AsyncSession) -> int:
        result = await session.execute(
            select(func.count(User.id)).where(
                and_(User.role == UserRole.ADMIN, User.is_active == True)
            )
        )
        return result.scalar_one()

    @staticmethod
    async def create_user(
        session: AsyncSession,
        email: str,
        name: str,
        password: str,
        role: UserRole = UserRole.USER
    ) -> User:
        UserService.validate_new_password(password)
        normalized_email = email.strip().lower()
        existing = await UserService.get_by_email(session, normalized_email)
        if existing:
            raise UserServiceException(f"Użytkownik o adresie email '{normalized_email}' już istnieje.")
        
        user = User(
            email=normalized_email,
            name=name.strip(),
            password_hash=hash_password(password),
            role=role,
            is_active=True
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    def validate_new_password(password: str) -> None:
        if len(password or "") < MIN_PASSWORD_LENGTH:
            raise UserServiceException(f"Hasło musi mieć co najmniej {MIN_PASSWORD_LENGTH} znaków.")

    @staticmethod
    async def admin_reset_password(session: AsyncSession, target_user_id: int, new_password: str) -> User:
        """Set a temporary password chosen by an admin. Existing sessions of that user
        stop working because the session token is bound to the password hash."""
        user = await UserService.get_by_id(session, target_user_id)
        if not user:
            raise UserServiceException("Użytkownik nie istnieje.")
        UserService.validate_new_password(new_password)
        user.password_hash = hash_password(new_password)
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def toggle_active(session: AsyncSession, target_user_id: int) -> User:
        user = await UserService.get_by_id(session, target_user_id)
        if not user:
            raise UserServiceException("Użytkownik nie istnieje.")
        
        # If user is currently active admin and we want to deactivate
        if user.is_active and user.role == UserRole.ADMIN:
            active_admins = await UserService.count_active_admins(session)
            if active_admins <= 1:
                raise UserServiceException("Nie można dezaktywować jedynego aktywnego administratora w systemie.")
        
        user.is_active = not user.is_active
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def update_role(session: AsyncSession, target_user_id: int, new_role: UserRole) -> User:
        user = await UserService.get_by_id(session, target_user_id)
        if not user:
            raise UserServiceException("Użytkownik nie istnieje.")
        
        # If user is admin and demoting to user
        if user.role == UserRole.ADMIN and new_role != UserRole.ADMIN and user.is_active:
            active_admins = await UserService.count_active_admins(session)
            if active_admins <= 1:
                raise UserServiceException("Nie można odebrać uprawnień jedynemu aktywnemu administratorowi w systemie.")
        
        user.role = new_role
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def change_password(
        session: AsyncSession,
        user: User,
        current_password: str,
        new_password: str,
        confirm_password: str
    ) -> User:
        if not user or not user.is_active:
            raise UserServiceException("Nieaktywny użytkownik nie może zmienić hasła.")

        if not current_password:
            raise UserServiceException("Aktualne hasło jest wymagane.")

        if not verify_password(current_password, user.password_hash):
            raise UserServiceException("Aktualne hasło jest nieprawidłowe.")

        if not new_password:
            raise UserServiceException("Nowe hasło nie może być puste.")

        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise UserServiceException(f"Nowe hasło musi mieć co najmniej {MIN_PASSWORD_LENGTH} znaków.")

        if new_password != confirm_password:
            raise UserServiceException("Nowe hasło i jego potwierdzenie nie są identyczne.")

        if verify_password(new_password, user.password_hash):
            raise UserServiceException("Nowe hasło musi różnić się od dotychczasowego hasła.")

        user.password_hash = hash_password(new_password)
        await session.commit()
        await session.refresh(user)
        return user

