from pydantic import BaseModel
from typing import Optional, Any, List
from datetime import datetime
import uuid

class ProjectBase(BaseModel):
    name: str
    description: str

class ProjectCreate(ProjectBase):
    pass

class ProjectResponse(ProjectBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    status: str
    sandbox_port: Optional[int] = None
    blockhost_project_id: Optional[str] = None
    blockhost_deployment_id: Optional[str] = None
    blockhost_database_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    role: str
    content: str
    tool_calls: Optional[Any] = None
    created_at: datetime

    class Config:
        from_attributes = True

class FileItem(BaseModel):
    path: str
    name: str
    is_dir: bool
    size: Optional[int] = None
    depth: int = 0

class FileContentResponse(BaseModel):
    path: str
    content: str

class FileUpdateRequest(BaseModel):
    path: str
    content: str

class VersionResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    message: str
    created_at: datetime

    class Config:
        from_attributes = True

