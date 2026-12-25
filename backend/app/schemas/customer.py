from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CustomerCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    email: str = Field(min_length=3, max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    password: str = Field(min_length=6, max_length=200)

    @field_validator("email")
    @classmethod
    def norm_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("A valid email address is required.")
        return v


class CustomerStatusUpdate(BaseModel):
    is_active: bool


class CustomerRead(BaseModel):
    id: int
    user_id: int | None = None
    name: str
    company_name: str | None = None
    email: str
    phone: str | None = None
    address: str | None = None
    is_active: bool
