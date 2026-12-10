
from celery import Celery
from celery.schedules import crontab
from app import app

def create_celery():
    celery = Celery(
        app.import_name,
        broker=app.config["REDIS_URL"],
        backend=app.config["REDIS_URL"]
    )

    celery.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Kolkata",
        enable_utc=True,
        beat_schedule={
            "daily-trek-reminders": {
                "task": "tasks.jobs.daily_reminders",
                "schedule": crontab(hour=8, minute=0)
            },
            "monthly-activity-report": {
                "task": "tasks.jobs.monthly_report",
                "schedule": crontab(day_of_month=1, hour=8, minute=0)
            }
        }
    )

    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery

celery = create_celery()
import tasks.jobs
