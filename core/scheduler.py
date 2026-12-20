from apscheduler.schedulers.background import BackgroundScheduler

from core.collector import collect_all

_scheduler = None


def start_scheduler(interval_minutes: int = 60) -> BackgroundScheduler:
    """Start a background job that re-runs collect_all on a fixed interval.
    Safe to call more than once — only the first call actually starts it."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(collect_all, "interval", minutes=interval_minutes)
    _scheduler.start()
    return _scheduler
