from statistics import mean
from datetime import date, timedelta
from collections import defaultdict
import numpy as np
from sqlalchemy.orm import Session
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from ..models import DailyLog, Transaction, Task, AcademicRecord, HabitEntry

def _study_forecast(logs):
    # Chronological sliding-window supervised learning: previous 3 daily values -> next value.
    values = [float(x.study_hours) for x in sorted(logs, key=lambda x: x.log_date)]
    X, y = [], []
    for i in range(3, len(values)):
        X.append(values[i-3:i])
        y.append(values[i])
    if len(X) < 7:
        return None
    model = RandomForestRegressor(n_estimators=100, random_state=42, min_samples_leaf=2)
    model.fit(np.asarray(X), np.asarray(y))
    estimate = float(model.predict([values[-3:]])[0])
    return round(max(0, min(24, estimate)), 2)

def _expense_forecast(txns):
    # Build a daily series including zero-spend days, then fit a local trend model.
    if not txns:
        return None
    by_day = defaultdict(float)
    for t in txns:
        by_day[t.txn_date] += float(t.amount)
    first, last = min(by_day), max(by_day)
    span = (last - first).days + 1
    if span < 7:
        return None
    y = np.array([by_day.get(first + timedelta(days=i), 0.0) for i in range(span)])
    X = np.arange(span).reshape(-1, 1)
    model = LinearRegression().fit(X, y)
    future_x = np.arange(span, span + 30).reshape(-1, 1)
    predicted = np.maximum(model.predict(future_x), 0)
    return round(float(predicted.sum()), 2)

def predict_for_user(db: Session, user_id: int):
    output = []
    logs = db.query(DailyLog).filter_by(user_id=user_id).order_by(DailyLog.log_date.asc()).limit(365).all()
    if len(logs) >= 10:
        estimate = _study_forecast(logs)
        output.append({
            "category": "productivity", "title": "Next-day study-time estimate",
            "estimate": estimate, "confidence": min(0.75, len(logs)/40),
            "explanation": f"A user-specific Random Forest was fitted to {len(logs)} chronological daily logs using three-day study-hour windows. This is an experimental estimate, not a target or guarantee."
        })
    elif len(logs) >= 3:
        avg_study = mean(x.study_hours for x in logs[-30:])
        output.append({
            "category": "productivity", "title": "Recent study-time baseline",
            "estimate": round(avg_study, 2), "confidence": min(0.45, len(logs)/40),
            "explanation": f"Descriptive average from {len(logs)} logs. Add more history before fitting the local prediction model."
        })
    else:
        output.append({
            "category": "productivity", "title": "Not enough personal history yet",
            "estimate": None, "confidence": 0.0,
            "explanation": "Add at least three daily logs for a baseline; ten or more are needed for the initial local ML model."
        })

    txns = db.query(Transaction).filter_by(user_id=user_id, kind="expense").order_by(Transaction.txn_date.asc()).limit(1000).all()
    if txns:
        forecast = _expense_forecast(txns)
        days = max(1, (max(t.txn_date for t in txns) - min(t.txn_date for t in txns)).days + 1)
        daily_avg = sum(t.amount for t in txns) / days
        output.append({
            "category": "finance", "title": "Estimated next-30-day expenses",
            "estimate": forecast if forecast is not None else round(daily_avg * 30, 2),
            "confidence": min(0.65, days/60) if forecast is not None else min(0.3, len(txns)/30),
            "explanation": (f"A local Linear Regression model was fitted to {days} daily spending observations, including zero-spend days. This trend can be unstable with short or irregular histories." if forecast is not None else f"Simple average-rate baseline from {len(txns)} records across {days} days. Record at least seven days of history to fit the local trend model.")
        })
    else:
        output.append({
            "category": "finance", "title": "Build your spending baseline",
            "estimate": None, "confidence": 0.0,
            "explanation": "Add expense records before a spending estimate is available."
        })

    open_tasks = db.query(Task).filter_by(user_id=user_id, completed=False).all()
    overdue = [t for t in open_tasks if t.due_date and t.due_date < date.today()]
    output.append({
        "category": "productivity", "title": "Open task review",
        "estimate": float(len(overdue)), "confidence": 1.0,
        "explanation": f"You have {len(open_tasks)} open tasks, including {len(overdue)} overdue tasks."
    })

    academic = db.query(AcademicRecord).filter_by(user_id=user_id).all()
    if academic:
        pct = mean((a.score / a.max_score) * 100 for a in academic)
        output.append({
            "category": "academic", "title": "Recorded assessment average",
            "estimate": round(pct, 1), "confidence": min(0.8, len(academic)/20),
            "explanation": f"Average percentage across {len(academic)} recorded assessments. This is descriptive, not a guaranteed exam prediction."
        })

    habits = db.query(HabitEntry).filter_by(user_id=user_id).order_by(HabitEntry.entry_date.desc()).limit(30).all()
    if habits:
        rate = sum(1 for h in habits if h.completed) / len(habits) * 100
        output.append({
            "category": "lifestyle", "title": "Recent habit completion rate",
            "estimate": round(rate, 1), "confidence": min(0.8, len(habits)/30),
            "explanation": f"{sum(1 for h in habits if h.completed)} of {len(habits)} recent habit entries were completed."
        })
    return output

def spending_simulation(baseline_daily: float, daily_change: float, days: int):
    new_daily = max(0, baseline_daily + daily_change)
    return {
        "baseline_total": round(baseline_daily * days, 2),
        "scenario_total": round(new_daily * days, 2),
        "difference": round((baseline_daily - new_daily) * days, 2),
        "days": days
    }
