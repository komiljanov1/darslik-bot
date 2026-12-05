from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class AnswerOptionIn(BaseModel):
    option_label: str = Field(..., pattern="^[ABCD]$")
    option_text: str = Field(..., min_length=1, max_length=1000)
    is_correct: bool = False


class AnswerOptionOut(BaseModel):
    id: int
    option_label: str
    option_text: str
    is_correct: bool

    model_config = {"from_attributes": True}


class QuestionCreate(BaseModel):
    question_text: str = Field(..., min_length=2, max_length=3000)
    explanation: Optional[str] = Field(default=None, max_length=2000)
    order_num: int = Field(default=1, ge=1)
    options: list[AnswerOptionIn] = Field(..., min_length=4, max_length=4)

    @model_validator(mode="after")
    def validate_four_options_one_correct(self) -> "QuestionCreate":
        labels = {opt.option_label for opt in self.options}
        if labels != {"A", "B", "C", "D"}:
            raise ValueError("Har bir savolda A, B, C, D variantlari bo'lishi shart.")
        correct_count = sum(1 for opt in self.options if opt.is_correct)
        if correct_count != 1:
            raise ValueError("Har bir savolda faqat bitta to'g'ri javob belgilanishi shart.")
        return self


class QuestionUpdate(BaseModel):
    question_text: Optional[str] = Field(default=None, min_length=2, max_length=3000)
    explanation: Optional[str] = Field(default=None, max_length=2000)
    order_num: Optional[int] = Field(default=None, ge=1)
    options: Optional[list[AnswerOptionIn]] = Field(default=None, min_length=4, max_length=4)

    @model_validator(mode="after")
    def validate_four_options_one_correct(self) -> "QuestionUpdate":
        if self.options is not None:
            labels = {opt.option_label for opt in self.options}
            if labels != {"A", "B", "C", "D"}:
                raise ValueError("Har bir savolda A, B, C, D variantlari bo'lishi shart.")
            correct_count = sum(1 for opt in self.options if opt.is_correct)
            if correct_count != 1:
                raise ValueError("Har bir savolda faqat bitta to'g'ri javob belgilanishi shart.")
        return self


class QuestionOut(BaseModel):
    id: int
    test_id: int
    question_text: str
    explanation: Optional[str] = None
    order_num: int
    options: list[AnswerOptionOut] = []

    model_config = {"from_attributes": True}


class TestCreate(BaseModel):
    course_id: int
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="", max_length=2000)
    pass_percentage: int = Field(default=60, ge=1, le=100)
    is_active: bool = True


class TestUpdate(BaseModel):
    course_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    pass_percentage: Optional[int] = Field(default=None, ge=1, le=100)
    is_active: Optional[bool] = None


class TestOut(BaseModel):
    id: int
    course_id: int
    course_title: str = ""
    subject_name: str = ""
    title: str
    description: str
    pass_percentage: int
    is_active: bool
    questions_count: int = 0
    attempts_count: int = 0
    average_score: float = 0.0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TestDetailOut(TestOut):
    questions: list[QuestionOut] = []
