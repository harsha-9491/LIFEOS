import csv, io
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy import func
from .database import get_db
from .models import User, Task, DailyLog, Transaction, AcademicRecord, Habit, HabitEntry, Goal, CalendarEvent, Prediction, Consent
from .schemas import *
from .security import hash_password, verify_password, create_token, current_user
from .ml.engine import predict_for_user, spending_simulation
from .config import settings

router = APIRouter()

@router.post("/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=data.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    user = User(email=data.email.lower(), hashed_password=hash_password(data.password), full_name=data.full_name)
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": UserOut.model_validate(user)}

@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=form.username.lower()).first()
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": UserOut.model_validate(user)}

@router.get("/me")
def me(user: User = Depends(current_user)):
    return UserOut.model_validate(user)

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    tasks = db.query(Task).filter_by(user_id=user.id).all()
    logs = db.query(DailyLog).filter_by(user_id=user.id).order_by(DailyLog.log_date.desc()).limit(7).all()
    txns = db.query(Transaction).filter_by(user_id=user.id, kind="expense").all()
    goals = db.query(Goal).filter_by(user_id=user.id).all()
    return {
        "tasks_total": len(tasks), "tasks_completed": sum(t.completed for t in tasks),
        "open_tasks": sum(not t.completed for t in tasks),
        "weekly_study_hours": round(sum(x.study_hours for x in logs), 1),
        "expense_total": round(sum(t.amount for t in txns if t.txn_date.month == date.today().month and t.txn_date.year == date.today().year), 2),
        "goals_total": len(goals), "average_goal_progress": round(sum(g.progress for g in goals)/len(goals), 1) if goals else 0
    }

@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Task).filter_by(user_id=user.id).order_by(Task.due_date.asc()).all()

@router.post("/tasks")
def create_task(data: TaskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = Task(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.patch("/tasks/{task_id}/complete")
def complete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = db.query(Task).filter_by(id=task_id, user_id=user.id).first()
    if not obj: raise HTTPException(404, "Task not found")
    obj.completed = not obj.completed; db.commit(); return obj

@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = db.query(Task).filter_by(id=task_id, user_id=user.id).first()
    if not obj: raise HTTPException(404, "Task not found")
    db.delete(obj); db.commit(); return {"ok": True}

@router.get("/daily-logs")
def list_logs(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(DailyLog).filter_by(user_id=user.id).order_by(DailyLog.log_date.desc()).limit(100).all()

@router.post("/daily-logs")
def add_log(data: DailyLogIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = DailyLog(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.get("/transactions")
def list_transactions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Transaction).filter_by(user_id=user.id).order_by(Transaction.txn_date.desc()).limit(300).all()

@router.post("/transactions")
def add_transaction(data: TransactionIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if data.kind not in ("expense", "income"): raise HTTPException(400, "kind must be expense or income")
    obj = Transaction(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.post("/transactions/import")
async def import_transactions(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not file.filename.lower().endswith(".csv"): raise HTTPException(400, "Upload a CSV file")
    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    count = 0
    for row in reader:
        try:
            obj = Transaction(user_id=user.id, txn_date=date.fromisoformat(row["date"]), amount=float(row["amount"]),
                              kind=row.get("kind", "expense"), category=row.get("category", "other"),
                              description=row.get("description", ""))
            if obj.kind not in ("expense", "income"): continue
            db.add(obj); count += 1
        except (ValueError, KeyError): continue
    db.commit()
    return {"imported": count}

@router.get("/academic")
def list_academic(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(AcademicRecord).filter_by(user_id=user.id).order_by(AcademicRecord.recorded_on.desc()).all()

@router.post("/academic")
def add_academic(data: AcademicIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if data.score > data.max_score: raise HTTPException(400, "Score cannot exceed maximum score")
    obj = AcademicRecord(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.get("/habits")
def list_habits(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Habit).filter_by(user_id=user.id).all()

@router.post("/habits")
def add_habit(data: HabitIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = Habit(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.post("/habits/{habit_id}/entries")
def habit_entry(habit_id: int, data: HabitEntryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    habit = db.query(Habit).filter_by(id=habit_id, user_id=user.id).first()
    if not habit: raise HTTPException(404, "Habit not found")
    obj = HabitEntry(user_id=user.id, habit_id=habit_id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.get("/goals")
def list_goals(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Goal).filter_by(user_id=user.id).all()

@router.post("/goals")
def add_goal(data: GoalIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = Goal(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.patch("/goals/{goal_id}")
def update_goal(goal_id: int, data: GoalIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = db.query(Goal).filter_by(id=goal_id, user_id=user.id).first()
    if not obj: raise HTTPException(404, "Goal not found")
    for k,v in data.model_dump().items(): setattr(obj,k,v)
    db.commit(); db.refresh(obj); return obj

@router.get("/events")
def list_events(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(CalendarEvent).filter_by(user_id=user.id).order_by(CalendarEvent.starts_at.asc()).all()

@router.post("/events")
def add_event(data: EventIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = CalendarEvent(user_id=user.id, **data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj

@router.post("/predictions/run")
def run_predictions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    results = predict_for_user(db, user.id)
    db.query(Prediction).filter_by(user_id=user.id).delete()
    for r in results: db.add(Prediction(user_id=user.id, **r))
    db.commit()
    return results

@router.get("/predictions")
def get_predictions(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(Prediction).filter_by(user_id=user.id).order_by(Prediction.created_at.desc()).all()

@router.post("/simulation/spending")
def simulate(data: SimulationIn, user: User = Depends(current_user)):
    return spending_simulation(data.baseline_daily, data.daily_change, data.days)

@router.get("/integrations")
def integrations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.query(Consent).filter_by(user_id=user.id).all()
    saved = {x.provider: x.enabled for x in rows}
    return [{"provider": p, "available": p == "openai" and bool(settings.openai_api_key), "enabled": saved.get(p, False)}
            for p in ["google_calendar", "apple_health", "google_fit", "openai"]]

@router.post("/integrations/{provider}/consent")
def set_consent(provider: str, enabled: bool, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if provider not in ["google_calendar", "apple_health", "google_fit", "openai"]:
        raise HTTPException(404, "Unknown provider")
    row = db.query(Consent).filter_by(user_id=user.id, provider=provider).first()
    if not row:
        row = Consent(user_id=user.id, provider=provider, enabled=enabled); db.add(row)
    else: row.enabled = enabled
    db.commit()
    return {"provider": provider, "enabled": enabled, "note": "Consent recorded. Provider OAuth/API credentials and sync implementation are still required."}

@router.get("/export")
def export_data(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return {
        "profile": {"email": user.email, "full_name": user.full_name},
        "tasks": [vars_safe(x) for x in db.query(Task).filter_by(user_id=user.id).all()],
        "daily_logs": [vars_safe(x) for x in db.query(DailyLog).filter_by(user_id=user.id).all()],
        "transactions": [vars_safe(x) for x in db.query(Transaction).filter_by(user_id=user.id).all()],
        "academic": [vars_safe(x) for x in db.query(AcademicRecord).filter_by(user_id=user.id).all()],
        "habits": [vars_safe(x) for x in db.query(Habit).filter_by(user_id=user.id).all()],
        "goals": [vars_safe(x) for x in db.query(Goal).filter_by(user_id=user.id).all()],
        "events": [vars_safe(x) for x in db.query(CalendarEvent).filter_by(user_id=user.id).all()]
    }

def vars_safe(obj):
    from datetime import date, datetime
    return {k: (v.isoformat() if isinstance(v, (date, datetime)) else v)
            for k,v in vars(obj).items() if not k.startswith("_") and k != "user"}

@router.post("/ai/chat")
def chat(data: ChatIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    tasks = db.query(Task).filter_by(user_id=user.id).all()
    logs = db.query(DailyLog).filter_by(user_id=user.id).order_by(DailyLog.log_date.desc()).limit(14).all()
    txns = db.query(Transaction).filter_by(user_id=user.id).order_by(Transaction.txn_date.desc()).limit(50).all()
    context = {
        "open_tasks": [t.title for t in tasks if not t.completed],
        "recent_daily_logs": [{"date": str(x.log_date), "study_hours": x.study_hours, "sleep_hours": x.sleep_hours} for x in logs],
        "recent_transactions": [{"date": str(x.txn_date), "amount": x.amount, "kind": x.kind, "category": x.category} for x in txns]
    }
    if settings.openai_api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            response = client.responses.create(
                model=settings.openai_model,
                instructions="You are LIFEOS, a careful personal planning assistant. Use only the supplied user context for personal facts. State uncertainty. Do not diagnose, guarantee predictions, or make external changes. Ask before consequential actions.",
                input=f"User context: {context}\nUser message: {data.message}"
            )
            return {"reply": response.output_text, "mode": "llm"}
        except Exception:
            pass
    msg = data.message.lower()
    if "task" in msg or "deadline" in msg:
        reply = f"You have {len(context['open_tasks'])} open tasks: " + (", ".join(context["open_tasks"][:8]) or "none recorded") + ". Add due dates to help me prioritize them."
    elif "study" in msg or "sleep" in msg:
        reply = f"I have {len(logs)} recent daily logs. " + ("Your recent average study time is %.1f hours and sleep is %.1f hours." % (sum(x.study_hours for x in logs)/len(logs), sum(x.sleep_hours for x in logs)/len(logs)) if logs else "Add daily logs so I can analyze your routine.")
    elif "spend" in msg or "expense" in msg or "money" in msg:
        expenses = [x.amount for x in txns if x.kind == "expense"]
        reply = f"I can see {len(expenses)} recent expense records totaling {sum(expenses):.2f}. Add more records for a useful spending trend."
    else:
        reply = "I'm your LIFEOS assistant. I can summarize your saved tasks, study/sleep logs and transactions. For richer natural-language reasoning, configure OPENAI_API_KEY on the backend. You can ask about your tasks, study routine or spending."
    return {"reply": reply, "mode": "local"}
