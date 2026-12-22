"""Bentuk API peran dan anggota usaha."""

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PermissionOut(BaseModel):
    key: str
    label: str
    explanation: str


class PermissionGroupOut(BaseModel):
    key: str
    label: str
    permissions: list[PermissionOut]


class RoleOut(BaseModel):
    id: str
    name: str
    owner: bool
    permissions: list[str]
    members: int


class RoleIn(Strict):
    name: str = Field(min_length=1, max_length=60)
    permissions: list[str] = Field(max_length=200)


class MemberOut(BaseModel):
    id: str
    account_id: str
    name: str
    role_id: str
    role_name: str
    owner: bool
    outlet_ids: list[str]
    you: bool


class CandidateOut(BaseModel):
    pos_user_id: str
    name: str
    outlet_id: str | None
    # Perannya di kasir sudah memegang izin Masuk ke Management, jadi tinggal diberi peran di sini.
    management_access: bool


class MemberIn(Strict):
    pos_user_id: str = Field(min_length=36, max_length=36)
    role_id: str = Field(min_length=36, max_length=36)
    outlet_ids: list[str] = Field(default_factory=list, max_length=500)


class MemberPatch(Strict):
    role_id: str = Field(min_length=36, max_length=36)
    outlet_ids: list[str] = Field(default_factory=list, max_length=500)
