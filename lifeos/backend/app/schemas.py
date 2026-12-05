from datetime import date, datetime
from pydantic import BaseModel, EmailStr, ConfigDict, Field

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = ""

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    model_config = ConfigDict(from_attributes=True)

class TaskIn(BaseModel):
    title: str
    description: str = ""
    due_date: date | None = None
    priority: str = "medium"
    category: str = "personal"

class TaskOut(TaskIn):
    id: int
    completed: bool
    model_config = ConfigDict(from_attributes=True)

class DailyLogIn(BaseModel):
    log_date: date = date.today()
    study_hours: float = Field(default=0, ge=0, le=24)
    sleep_hours: float = Field(default=0, ge=0, le=24)
    exercise_minutes: int = Field(default=0, ge=0, le=1440)
    mood_score: int | None = Field(default=None, ge=1, le=10)
    notes: str = ""

class TransactionIn(BaseModel):
    txn_date: date = date.today()
    amount: float = Field(gt=0)
    kind: str = "expense"
    category: str = "other"
    description: str = ""

class AcademicIn(BaseModel):
    subject: str
    assessment: str = "Test"
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    attendance_percent: float = Field(default=0, ge=0, le=100)
    recorded_on: date = date.today()

class HabitIn(BaseModel):
    name: str
    target_per_week: int = Field(default=5, ge=1, le=7)

class HabitEntryIn(BaseModel):
    entry_date: date = date.today()
    completed: bool = True

class GoalIn(BaseModel):
    title: str
    domain: str = "personal"
    target_date: date | None = None
    progress: float = Field(default=0, ge=0, le=100)
    notes: str = ""

class EventIn(BaseModel):
    title: str
    starts_at: datetime
    ends_at: datetime | None = None

class ChatIn(BaseModel):
    message: str

class SimulationIn(BaseModel):
    daily_change: float = 0
    days: int = Field(default=30, ge=1, le=365)
    baseline_daily: float = Field(default=0, ge=0)
