from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, EmailStr
from app.database import get_db
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/users", tags=["users"])


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    grade: int | None
    school_name: str | None
    timezone: str
    config_json: dict

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    full_name: str | None = None
    grade: int | None = None
    school_name: str | None = None
    timezone: str | None = None


class ConfigUpdate(BaseModel):
    config_json: dict


@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "grade": user.grade,
        "school_name": user.school_name,
        "timezone": user.timezone,
        "config_json": user.config_json,
    }


@router.put("/me", response_model=UserOut)
async def update_me(body: UserUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    await db.commit()
    await db.refresh(user)
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "grade": user.grade,
        "school_name": user.school_name,
        "timezone": user.timezone,
        "config_json": user.config_json,
    }


@router.get("/me/config")
async def get_config(user: User = Depends(get_current_user)):
    return user.config_json


@router.put("/me/config")
async def update_config(body: ConfigUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm.attributes import flag_modified
    user.config_json = body.config_json
    flag_modified(user, "config_json")
    await db.commit()
    return user.config_json


@router.patch("/me/config/{section}")
async def patch_config_section(
    section: str,
    body: dict,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy.orm.attributes import flag_modified
    config = dict(user.config_json or {})
    config[section] = body
    user.config_json = config
    flag_modified(user, "config_json")
    await db.commit()
    return config
