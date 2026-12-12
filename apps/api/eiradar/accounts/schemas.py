from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints

Locale = Literal["pt-BR", "en"]
Theme = Literal["system", "light", "dark"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Login(Input):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Registration(Login):
    name: Name
    password: Password
    locale: Locale = "pt-BR"
    theme: Theme = "system"


class Profile(Input):
    name: Name


class Preferences(Input):
    locale: Locale
    theme: Theme


class PasswordChange(Input):
    current_password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    new_password: Password


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    name: str
    locale: Locale
    theme: Theme
    created_at: datetime


class ErrorBody(BaseModel):
    code: str


class Status(BaseModel):
    status: Literal["ok", "unavailable"]
