from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class TxTypeEnum(str, Enum):
    income = "income"
    expense = "expense"


class PlanTypeEnum(str, Enum):
    default_502030 = "default_502030"
    custom = "custom"


# --- Auth ---
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = ""
    location: str = "Bengaluru, India"
    locale: str = "en-IN"
    net_worth_hint: float | None = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    location: str
    locale: str
    currency: str
    net_worth_hint: float
    avatar_data: str | None = None
    created_at: datetime


class UserUpdate(BaseModel):
    full_name: str | None = None
    location: str | None = None
    locale: str | None = None
    net_worth_hint: float | None = None
    avatar_data: str | None = Field(default=None, max_length=750_000)

    @field_validator("avatar_data")
    @classmethod
    def strip_empty_avatar(cls, v: str | None) -> str | None:
        if v is not None and len(v.strip()) == 0:
            return None
        return v


# --- Transactions ---
class TransactionCreate(BaseModel):
    tx_type: TxTypeEnum
    amount: float = Field(gt=0)
    category: str = "Misc"
    description: str = ""
    raw_text: str | None = None
    occurred_on: date | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tx_type: TxTypeEnum
    amount: float
    category: str
    description: str
    raw_text: str | None
    occurred_on: date


class ParsePlainRequest(BaseModel):
    text: str


class ParsedLine(BaseModel):
    amount: float
    category: str
    description: str
    suggested_type: TxTypeEnum = TxTypeEnum.expense


class ParsePlainResponse(BaseModel):
    items: list[ParsedLine]


# --- Budget ---
class BudgetOut(BaseModel):
    plan_type: PlanTypeEnum
    needs_pct: float
    wants_pct: float
    savings_pct: float
    monthly_income_baseline: float | None


class BudgetUpdate(BaseModel):
    plan_type: PlanTypeEnum | None = None
    needs_pct: float | None = Field(default=None, ge=0, le=100)
    wants_pct: float | None = Field(default=None, ge=0, le=100)
    savings_pct: float | None = Field(default=None, ge=0, le=100)
    monthly_income_baseline: float | None = Field(default=None, ge=0)


# --- Goals ---
class GoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    target_amount: float = Field(ge=0)
    saved_amount: float = Field(ge=0)


class GoalUpdate(BaseModel):
    name: str | None = None
    target_amount: float | None = Field(default=None, ge=0)
    saved_amount: float | None = Field(default=None, ge=0)


class GoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    target_amount: float
    saved_amount: float
    progress_pct: float


# --- Dashboard ---
class MonthlyPoint(BaseModel):
    month: str
    income: float
    expenses: float


class CategorySlice(BaseModel):
    label: str
    amount: float


class DashboardSummary(BaseModel):
    monthly_income: float
    monthly_expenses: float
    monthly_saved: float
    savings_rate_pct: float
    net_worth_hint: float
    income_vs_expenses_6m: list[MonthlyPoint]
    spending_by_category: list[CategorySlice]
    goals: list[GoalOut]
    biggest_expense_category: str | None
    top_category_amount: float
    invested_ytd_hint: float


# --- Scenario ---
class ScenarioRequest(BaseModel):
    monthly_income: float = Field(ge=0)
    rent: float = Field(ge=0)
    food_groceries: float = Field(ge=0)
    other_fixed: float = Field(default=5000, ge=0)


class ScenarioResponse(BaseModel):
    monthly_surplus: float
    annual_savings: float
    savings_rate_pct: float
    five_year_corpus: float
    twelve_month_cumulative: list[float]


# --- Community ---
class CommunityBenchmarks(BaseModel):
    region: str
    peer_count: int
    savings_rate_distribution: list[int]
    bucket_labels: list[str]
    median_savings_rate_pct: float
    your_savings_rate_pct: float | None = None
    percentile_above_peers: float | None = None
    headline: str


# --- Tips ---
class TipCard(BaseModel):
    tag: str
    title: str
    body: str
    action: str


class TipsResponse(BaseModel):
    locale: str
    tips: list[TipCard]
