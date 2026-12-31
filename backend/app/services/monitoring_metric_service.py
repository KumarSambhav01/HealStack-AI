from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.monitoring_metric import MonitoringMetric


def create_monitoring_metric(
    db: Session,
    metrics: dict,
    computer_id: int = LOCAL_COMPUTER_ID
):
    try:
        metric = MonitoringMetric(
            computer_id=computer_id,
            cpu_usage=metrics["cpu_usage"],
            memory_usage=metrics["memory_usage"],
            disk_usage=metrics["disk_usage"]
        )

        db.add(metric)

        db.commit()

        db.refresh(metric)

        print(
            f"[METRICS SAVED] "
            f"COMPUTER={computer_id} "
            f"ID={metric.id} "
            f"CPU={metric.cpu_usage} "
            f"MEM={metric.memory_usage} "
            f"DISK={metric.disk_usage}"
        )

        return metric

    except Exception:
        db.rollback()
        raise


def get_all_metrics(
    db: Session,
    limit: Optional[int] = None,
    computer_id: int = LOCAL_COMPUTER_ID
):
    query = (
        db.query(MonitoringMetric)
        .filter(MonitoringMetric.computer_id == computer_id)
        .order_by(MonitoringMetric.created_at.desc())
    )

    if limit:
        query = query.limit(limit)

    return query.all()


def get_latest_metric(
    db: Session,
    computer_id: int = LOCAL_COMPUTER_ID
):
    return (
        db.query(MonitoringMetric)
        .filter(MonitoringMetric.computer_id == computer_id)
        .order_by(MonitoringMetric.created_at.desc())
        .first()
    )


def get_metrics_summary(
    db: Session,
    computer_id: int = LOCAL_COMPUTER_ID
):
    total_records, avg_cpu, avg_memory, avg_disk = (
        db.query(
            func.count(),
            func.avg(MonitoringMetric.cpu_usage),
            func.avg(MonitoringMetric.memory_usage),
            func.avg(MonitoringMetric.disk_usage)
        )
        .filter(MonitoringMetric.computer_id == computer_id)
        .one()
    )

    return {
        "total_records": total_records,
        "avg_cpu": round(avg_cpu or 0, 2),
        "avg_memory": round(avg_memory or 0, 2),
        "avg_disk": round(avg_disk or 0, 2)
    }
