from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SubjectBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    slug: Optional[str] = Field(default=None, max_length=150)
    icon: str = Field(default="📚", max_length=32)
    description: str = Field(default="", max_length=2000)
    image_url: Optional[str] = Field(default=None, max_length=500)
    sort_order: int = 0
    is_active: bool = True


class SubjectCreate(SubjectBase):
    pass


class SubjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    slug: Optional[str] = Field(default=None, max_length=150)
    icon: Optional[str] = Field(default=None, max_length=32)
    description: Optional[str] = Field(default=None, max_length=2000)
    image_url: Optional[str] = Field(default=None, max_length=500)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class SubjectOut(BaseModel):
    id: int
    name: str
    slug: str
    icon: str
    description: str
    image_url: Optional[str] = None
    sort_order: int
    is_active: bool
    courses_count: int = 0
    lessons_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CourseBase(BaseModel):
    subject_id: int
    title: str = Field(..., min_length=2, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=200)
    description: str = Field(default="", max_length=4000)
    is_free: bool = False
    sort_order: int = 0
    is_active: bool = True


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    subject_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    is_free: Optional[bool] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class CourseOut(BaseModel):
    id: int
    subject_id: int
    subject_name: str = ""
    title: str
    slug: str
    description: str
    is_free: bool
    sort_order: int
    is_active: bool
    lessons_count: int = 0
    tests_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LessonBase(BaseModel):
    course_id: int
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="", max_length=4000)
    order_num: int = Field(default=1, ge=1)
    telegram_file_id: Optional[str] = Field(default=None, max_length=512)
    telegram_file_unique_id: Optional[str] = Field(default=None, max_length=255)
    backup_file_id: Optional[str] = Field(default=None, max_length=512)
    duration_seconds: Optional[int] = Field(default=None, ge=0)
    is_active: bool = True


class LessonCreate(LessonBase):
    pass


class LessonUpdate(BaseModel):
    course_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    order_num: Optional[int] = Field(default=None, ge=1)
    telegram_file_id: Optional[str] = Field(default=None, max_length=512)
    telegram_file_unique_id: Optional[str] = Field(default=None, max_length=255)
    backup_file_id: Optional[str] = Field(default=None, max_length=512)
    duration_seconds: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class LessonReorderItem(BaseModel):
    lesson_id: int
    order_num: int = Field(..., ge=1)


class LessonReorderRequest(BaseModel):
    items: list[LessonReorderItem]


class LessonOut(BaseModel):
    id: int
    course_id: int
    course_title: str = ""
    subject_id: Optional[int] = None
    subject_name: str = ""
    title: str
    description: str
    order_num: int
    telegram_file_id: Optional[str] = None
    telegram_file_unique_id: Optional[str] = None
    backup_file_id: Optional[str] = None
    backup_channel_message_id: Optional[int] = None
    duration_seconds: Optional[int] = None
    is_active: bool
    has_video: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VideoFileIdBackupItem(BaseModel):
    lesson_id: int
    course_slug: str
    lesson_title: str
    order_num: int
    telegram_file_id: Optional[str] = None
    telegram_file_unique_id: Optional[str] = None
    backup_file_id: Optional[str] = None
    backup_channel_message_id: Optional[int] = None


class VideoFileIdImportRequest(BaseModel):
    items: list[VideoFileIdBackupItem]
