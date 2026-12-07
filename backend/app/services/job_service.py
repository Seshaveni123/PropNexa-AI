from datetime import datetime, timedelta, timezone
import json
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.integration import BackgroundJob
from app.schemas.integration import BackgroundJobResponse


def enqueue_job(
    db: Session,
    agency_id: int,
    job_type: str,
    payload: Dict[str, Any],
    idempotency_key: Optional[str] = None,
    max_attempts: int = 3,
    commit: bool = True,
) -> BackgroundJob:
    """Persist a background job in SQLite with idempotency protection."""
    if idempotency_key:
        existing = (
            db.query(BackgroundJob)
            .filter(
                BackgroundJob.agency_id == agency_id,
                BackgroundJob.idempotency_key == idempotency_key,
                BackgroundJob.status.in_(["pending", "running", "completed"]),
            )
            .first()
        )
        if existing:
            return existing

    job = BackgroundJob(
        agency_id=agency_id,
        job_type=job_type,
        payload_json=json.dumps(payload),
        idempotency_key=idempotency_key,
        status="pending",
        attempts=0,
        max_attempts=max_attempts,
        next_run_at=datetime.now(timezone.utc),
    )
    db.add(job)
    if commit:
        db.commit()
        db.refresh(job)
    else:
        db.flush()
    return job


def mark_job_completed(db: Session, job: BackgroundJob, commit: bool = True) -> None:
    job.status = "completed"
    job.attempts += 1
    job.last_error = None
    job.updated_at = datetime.now(timezone.utc)
    if commit:
        db.commit()


def mark_job_failed(
    db: Session, job: BackgroundJob, error_message: str, commit: bool = True
) -> None:
    job.attempts += 1
    job.last_error = error_message[:1000]
    if job.attempts >= job.max_attempts:
        job.status = "dead_letter"
    else:
        # Exponential backoff: 30s, 120s, 480s
        backoff_seconds = 30 * (4 ** max(0, job.attempts - 1))
        job.status = "failed"
        job.next_run_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
    job.updated_at = datetime.now(timezone.utc)
    if commit:
        db.commit()


def list_jobs(
    db: Session, agency_id: int, status_filter: Optional[str] = None, limit: int = 50
) -> List[BackgroundJobResponse]:
    q = db.query(BackgroundJob).filter(BackgroundJob.agency_id == agency_id)
    if status_filter:
        q = q.filter(BackgroundJob.status == status_filter)
    rows = q.order_by(BackgroundJob.created_at.desc()).limit(limit).all()
    return [
        BackgroundJobResponse(
            id=r.id,
            agency_id=r.agency_id,
            job_type=r.job_type,
            status=r.status,
            attempts=r.attempts,
            max_attempts=r.max_attempts,
            last_error=r.last_error,
            next_run_at=r.next_run_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


def process_pending_jobs(
    db: Session,
    agency_id: int,
    handlers: Dict[str, Callable[[Session, int, Dict[str, Any]], None]],
    limit: int = 25,
) -> Dict[str, int]:
    """Process retryable pending/failed jobs whose next_run_at <= now."""
    now = datetime.now(timezone.utc)
    jobs = (
        db.query(BackgroundJob)
        .filter(
            BackgroundJob.agency_id == agency_id,
            BackgroundJob.status.in_(["pending", "failed"]),
            BackgroundJob.attempts < BackgroundJob.max_attempts,
        )
        .order_by(BackgroundJob.next_run_at.asc())
        .limit(limit)
        .all()
    )

    processed = 0
    succeeded = 0
    failed = 0
    for j in jobs:
        run_at = j.next_run_at.replace(tzinfo=timezone.utc) if j.next_run_at.tzinfo is None else j.next_run_at
        if run_at > now:
            continue
        handler = handlers.get(j.job_type)
        if not handler:
            continue
        processed += 1
        j.status = "running"
        db.commit()
        try:
            payload = json.loads(j.payload_json or "{}")
            handler(db, agency_id, payload)
            mark_job_completed(db, j)
            succeeded += 1
        except Exception as exc:
            mark_job_failed(db, j, str(exc))
            failed += 1

    return {"processed": processed, "succeeded": succeeded, "failed": failed}
