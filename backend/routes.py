from calendar import month_abbr
from collections import defaultdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth_utils import create_access_token, get_current_user, hash_password, verify_password
from database import get_db
from models import BudgetProfile, Goal, PlanType, Transaction, TxType, User
from schemas import (
    BudgetOut,
    BudgetUpdate,
    CommunityBenchmarks,
    DashboardSummary,
    GoalCreate,
    GoalOut,
    GoalUpdate,
    MonthlyPoint,
    CategorySlice,
    ParsePlainRequest,
    ParsePlainResponse,
    PlanTypeEnum,
    ScenarioRequest,
    ScenarioResponse,
    TipsResponse,
    TipCard,
    TokenResponse,
    TransactionCreate,
    TransactionOut,
    TxTypeEnum,
    UserLogin,
    UserOut,
    UserRegister,
    UserUpdate,
)
from services.parse_plain import parse_plain_language

router = APIRouter(prefix="/api")


def _ensure_budget(db: Session, user: User) -> BudgetProfile:
    b = db.query(BudgetProfile).filter(BudgetProfile.user_id == user.id).first()
    if not b:
        b = BudgetProfile(user_id=user.id)
        db.add(b)
        db.commit()
        db.refresh(b)
    return b


def _goal_out(g: Goal) -> GoalOut:
    pct = min(100.0, (g.saved_amount / g.target_amount * 100) if g.target_amount else 0)
    return GoalOut(
        id=g.id,
        name=g.name,
        target_amount=g.target_amount,
        saved_amount=g.saved_amount,
        progress_pct=round(pct, 1),
    )


# --- Auth ---
@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: UserRegister, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name.strip() or email.split("@")[0].title(),
        location=body.location,
        locale=body.locale,
        net_worth_hint=body.net_worth_hint or 0.0,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _ensure_budget(db, user)
    return user


@router.post("/auth/login", response_model=TokenResponse)
def login(body: UserLogin, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    token = create_access_token(sub=user.email)
    return TokenResponse(access_token=token)


# --- Me ---
@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(get_current_user)]):
    return user


@router.patch("/me", response_model=UserOut)
def patch_me(
    body: UserUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    data = body.model_dump(exclude_unset=True)
    if "full_name" in data:
        user.full_name = data["full_name"] or ""
    if "location" in data:
        user.location = data["location"] or ""
    if "locale" in data:
        user.locale = data["locale"] or user.locale
    if "net_worth_hint" in data and data["net_worth_hint"] is not None:
        user.net_worth_hint = data["net_worth_hint"]
    if "avatar_data" in data:
        user.avatar_data = data["avatar_data"]
    db.commit()
    db.refresh(user)
    return user


# --- Parse (no persist) ---
@router.post("/transactions/parse", response_model=ParsePlainResponse)
def parse_transactions(body: ParsePlainRequest, user: Annotated[User, Depends(get_current_user)]):
    _ = user
    items = parse_plain_language(body.text)
    return ParsePlainResponse(items=items)


# --- Transactions ---
@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    limit: int = 100,
):
    q = (
        db.query(Transaction)
        .filter(Transaction.user_id == user.id)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .limit(min(limit, 500))
    )
    return q.all()


@router.post("/transactions", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    body: TransactionCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    tx = Transaction(
        user_id=user.id,
        tx_type=TxType.income if body.tx_type == TxTypeEnum.income else TxType.expense,
        amount=body.amount,
        category=body.category,
        description=body.description,
        raw_text=body.raw_text,
        occurred_on=body.occurred_on or date.today(),
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


@router.post("/transactions/from-text", response_model=list[TransactionOut])
def create_from_plain(
    body: ParsePlainRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    parsed = parse_plain_language(body.text)
    out: list[Transaction] = []
    for p in parsed:
        tx = Transaction(
            user_id=user.id,
            tx_type=TxType.income if p.suggested_type == TxTypeEnum.income else TxType.expense,
            amount=p.amount,
            category=p.category,
            description=p.description,
            raw_text=body.text[:2000],
            occurred_on=date.today(),
        )
        db.add(tx)
        out.append(tx)
    db.commit()
    for t in out:
        db.refresh(t)
    return out


@router.patch("/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    body: dict,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    tx = db.query(Transaction).filter(Transaction.id == transaction_id, Transaction.user_id == user.id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    # Update only provided fields
    if "description" in body:
        tx.description = body["description"]
    if "category" in body:
        tx.category = body["category"]
    if "amount" in body:
        tx.amount = body["amount"]
    if "tx_type" in body:
        tx.tx_type = TxType.income if body["tx_type"] == TxTypeEnum.income else TxType.expense
    if "occurred_on" in body:
        tx.occurred_on = body["occurred_on"]
    
    db.commit()
    db.refresh(tx)
    return tx


@router.delete("/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    tx = db.query(Transaction).filter(Transaction.id == transaction_id, Transaction.user_id == user.id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(tx)
    db.commit()
    return None


# --- Budget ---
def _budget_out(b: BudgetProfile) -> BudgetOut:
    return BudgetOut(
        plan_type=PlanTypeEnum(b.plan_type.value),
        needs_pct=b.needs_pct,
        wants_pct=b.wants_pct,
        savings_pct=b.savings_pct,
        monthly_income_baseline=b.monthly_income_baseline,
    )


@router.get("/budget", response_model=BudgetOut)
def get_budget(user: Annotated[User, Depends(get_current_user)], db: Session = Depends(get_db)):
    b = _ensure_budget(db, user)
    return _budget_out(b)


@router.put("/budget", response_model=BudgetOut)
def put_budget(
    body: BudgetUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    b = _ensure_budget(db, user)
    if body.plan_type is not None:
        b.plan_type = PlanType(body.plan_type.value)
        if b.plan_type == PlanType.default_502030:
            b.needs_pct, b.wants_pct, b.savings_pct = 50.0, 30.0, 20.0
    if b.plan_type == PlanType.custom:
        if body.needs_pct is not None:
            b.needs_pct = body.needs_pct
        if body.wants_pct is not None:
            b.wants_pct = body.wants_pct
        if body.savings_pct is not None:
            b.savings_pct = body.savings_pct
        total = b.needs_pct + b.wants_pct + b.savings_pct
        if abs(total - 100.0) > 0.01:
            raise HTTPException(status_code=400, detail="Custom plan percentages must sum to 100")
    if body.monthly_income_baseline is not None:
        b.monthly_income_baseline = body.monthly_income_baseline
    db.commit()
    db.refresh(b)
    return _budget_out(b)


# --- Goals ---
@router.get("/goals", response_model=list[GoalOut])
def list_goals(user: Annotated[User, Depends(get_current_user)], db: Session = Depends(get_db)):
    goals = db.query(Goal).filter(Goal.user_id == user.id).order_by(Goal.id.asc()).all()
    return [_goal_out(g) for g in goals]


@router.post("/goals", response_model=GoalOut, status_code=status.HTTP_201_CREATED)
def create_goal(
    body: GoalCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    if body.saved_amount > body.target_amount:
        raise HTTPException(status_code=400, detail="saved_amount cannot exceed target_amount")
    g = Goal(
        user_id=user.id,
        name=body.name,
        target_amount=body.target_amount,
        saved_amount=body.saved_amount,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return _goal_out(g)


@router.patch("/goals/{goal_id}", response_model=GoalOut)
def update_goal(
    goal_id: int,
    body: GoalUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    g = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Goal not found")
    if body.name is not None:
        g.name = body.name
    if body.target_amount is not None:
        g.target_amount = body.target_amount
    if body.saved_amount is not None:
        g.saved_amount = body.saved_amount
    if g.saved_amount > g.target_amount:
        raise HTTPException(status_code=400, detail="saved_amount cannot exceed target_amount")
    db.commit()
    db.refresh(g)
    return _goal_out(g)


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(
    goal_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    g = db.query(Goal).filter(Goal.id == goal_id, Goal.user_id == user.id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Goal not found")
    db.delete(g)
    db.commit()
    return None


def _iter_last_months(n: int) -> list[tuple[int, int]]:
    today = date.today()
    y, m = today.year, today.month
    out: list[tuple[int, int]] = []
    for _ in range(n):
        out.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(out))


# --- Dashboard ---
@router.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    today = date.today()
    y0, m0 = today.year, today.month

    def month_key(d: date) -> tuple[int, int]:
        return d.year, d.month

    txs = db.query(Transaction).filter(Transaction.user_id == user.id).all()
    income_m = defaultdict(float)
    expense_m = defaultdict(float)
    category_expense = defaultdict(float)
    for t in txs:
        key = month_key(t.occurred_on)
        if t.tx_type == TxType.income:
            income_m[key] += t.amount
        else:
            expense_m[key] += t.amount
            category_expense[t.category] += t.amount

    cur_key = (y0, m0)
    monthly_income = income_m.get(cur_key, 0.0)
    monthly_expenses = expense_m.get(cur_key, 0.0)

    b = _ensure_budget(db, user)
    if b.monthly_income_baseline and monthly_income == 0:
        monthly_income = b.monthly_income_baseline
    if monthly_income == 0 and income_m:
        monthly_income = max(income_m.values())

    monthly_saved = max(0.0, monthly_income - monthly_expenses)
    savings_rate = (monthly_saved / monthly_income * 100) if monthly_income > 0 else 0.0

    chart: list[MonthlyPoint] = []
    for y, m in _iter_last_months(6):
        label = f"{month_abbr[m]}"
        chart.append(
            MonthlyPoint(
                month=label,
                income=round(income_m.get((y, m), 0.0), 2),
                expenses=round(expense_m.get((y, m), 0.0), 2),
            )
        )

    slices: list[CategorySlice] = []
    for cat, amt in sorted(category_expense.items(), key=lambda x: -x[1])[:8]:
        if amt > 0:
            slices.append(CategorySlice(label=cat, amount=round(amt, 2)))

    goals = db.query(Goal).filter(Goal.user_id == user.id).all()
    goal_out = [_goal_out(g) for g in goals]

    biggest_cat = None
    top_amt = 0.0
    for cat, amt in category_expense.items():
        if amt > top_amt:
            top_amt = amt
            biggest_cat = cat

    y_start = date(today.year, 1, 1)
    invested_hint = sum(
        t.amount for t in txs if t.tx_type == TxType.expense and t.category == "Investing" and t.occurred_on >= y_start
    )
    if invested_hint == 0:
        invested_hint = round(monthly_saved * 6, 2)

    return DashboardSummary(
        monthly_income=round(monthly_income, 2),
        monthly_expenses=round(monthly_expenses, 2),
        monthly_saved=round(monthly_saved, 2),
        savings_rate_pct=round(savings_rate, 1),
        net_worth_hint=round(user.net_worth_hint, 2),
        income_vs_expenses_6m=chart,
        spending_by_category=slices,
        goals=goal_out,
        biggest_expense_category=biggest_cat,
        top_category_amount=round(top_amt, 2),
        invested_ytd_hint=round(invested_hint, 2),
    )


# --- Scenario (stateless) ---
@router.post("/scenarios/project", response_model=ScenarioResponse)
def project_scenario(body: ScenarioRequest, user: Annotated[User, Depends(get_current_user)]):
    _ = user
    fixed = body.rent + body.food_groceries + body.other_fixed
    surplus = body.monthly_income - fixed
    annual = surplus * 12
    rate = (surplus / body.monthly_income * 100) if body.monthly_income > 0 else 0.0
    five_y = surplus * 12 * 5
    cum: list[float] = []
    running = 0.0
    for _ in range(12):
        running += surplus
        cum.append(round(running, 2))
    return ScenarioResponse(
        monthly_surplus=round(surplus, 2),
        annual_savings=round(annual, 2),
        savings_rate_pct=round(rate, 1),
        five_year_corpus=round(five_y, 2),
        twelve_month_cumulative=cum,
    )


# --- Community (anonymized static + user context) ---
_BENGALURU_DIST = [120, 280, 520, 680, 540, 340, 220, 141]
_BUCKET_LABELS = ["0-5", "5-10", "10-15", "15-20", "20-25", "25-30", "30-35", "35+"]


def _percentile_from_rate(rate: float) -> float:
    if rate >= 35:
        return 95.0
    if rate >= 30:
        return 88.0
    if rate >= 25:
        return 78.0
    if rate >= 20:
        return 65.0
    if rate >= 15:
        return 52.0
    if rate >= 10:
        return 38.0
    if rate >= 5:
        return 22.0
    return 12.0


@router.get("/community/benchmarks", response_model=CommunityBenchmarks)
def community_benchmarks(
    user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
    region: str = "Bengaluru",
):
    today = date.today()
    cur = (today.year, today.month)
    txs = db.query(Transaction).filter(Transaction.user_id == user.id).all()
    income_m = defaultdict(float)
    expense_m = defaultdict(float)
    for t in txs:
        key = (t.occurred_on.year, t.occurred_on.month)
        if t.tx_type == TxType.income:
            income_m[key] += t.amount
        else:
            expense_m[key] += t.amount
    inc = income_m.get(cur, 0.0)
    exp = expense_m.get(cur, 0.0)
    b = _ensure_budget(db, user)
    if b.monthly_income_baseline and inc == 0:
        inc = b.monthly_income_baseline
    if inc == 0 and income_m:
        inc = max(income_m.values())
    saved = max(0.0, inc - exp)
    your_rate = (saved / inc * 100) if inc > 0 else None
    peer_count = 2841
    median = 18.0
    pct = round(_percentile_from_rate(your_rate), 1) if your_rate is not None else None
    headline = (
        f"You save {your_rate:.0f}% — better than {pct:.0f}% of your peers"
        if your_rate is not None and pct is not None
        else "Add income and expenses to see how you compare with peers"
    )
    return CommunityBenchmarks(
        region=region,
        peer_count=peer_count,
        savings_rate_distribution=_BENGALURU_DIST,
        bucket_labels=_BUCKET_LABELS,
        median_savings_rate_pct=median,
        your_savings_rate_pct=round(your_rate, 1) if your_rate is not None else None,
        percentile_above_peers=pct,
        headline=headline,
    )


_TIPS_BY_LOCALE: dict[str, list[TipCard]] = {
    "en-IN": [
        TipCard(
            tag="India Focus",
            title="PPF & ELSS benefits",
            body="Public Provident Fund offers tax-free returns. ELSS mutual funds qualify under Section 80C with long-term growth potential.",
            action="Start with ₹500/month in ELSS or PPF",
        ),
        TipCard(
            tag="Smart investing",
            title="SIP discipline",
            body="Rupee cost averaging reduces timing risk. Increase SIPs by 10% yearly to beat inflation.",
            action="Automate a monthly SIP on salary day",
        ),
        TipCard(
            tag="Banking",
            title="High-interest savings",
            body="Some small finance banks offer higher savings rates than large banks—compare post-tax yield.",
            action="Park emergency cash where yield beats inflation",
        ),
        TipCard(
            tag="50/30/20",
            title="Budget guardrails",
            body="Needs 50%, wants 30%, savings 20%. Adjust only when income or goals change materially.",
            action="Review allocation every quarter",
        ),
    ],
    "en": [
        TipCard(
            tag="Basics",
            title="Emergency fund first",
            body="Aim for 3–6 months of essential expenses in liquid savings before aggressive investing.",
            action="Set a monthly auto-transfer to savings",
        ),
        TipCard(
            tag="Investing",
            title="Low-cost index funds",
            body="Broad index funds keep fees low and diversify single-stock risk.",
            action="Pick one global or domestic index fund to start",
        ),
    ],
}


@router.get("/tips", response_model=TipsResponse)
def tips(
    user: Annotated[User, Depends(get_current_user)],
    locale: str | None = None,
):
    loc = locale if locale is not None else user.locale
    cards = _TIPS_BY_LOCALE.get(loc) or _TIPS_BY_LOCALE.get("en-IN") or next(iter(_TIPS_BY_LOCALE.values()))
    return TipsResponse(locale=loc, tips=cards)
