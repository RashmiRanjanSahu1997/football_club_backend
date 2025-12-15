from django.utils.timezone import make_aware
from apscheduler.schedulers.background import BackgroundScheduler
from django_apscheduler.jobstores import DjangoJobStore
from django.utils.timezone import now
from datetime import datetime, timedelta
from training.models import TrainingSession
from notification.services import notify_session_attendance
from django.utils.timezone import make_aware
from datetime import datetime
from zoneinfo import ZoneInfo
def check_sessions():
    cutoff_time = now() - timedelta(minutes=5)

    sessions = TrainingSession.objects.filter(attendance_notified=False)

    for session in sessions:
        # Build datetime from date + time_to
        session_end = datetime.combine(session.date, session.time_to)

        # Make timezone aware (Asia/Kolkata)
        session_end = make_aware(session_end, timezone=ZoneInfo("Asia/Kolkata"))

        if session_end <= cutoff_time:
            notify_session_attendance(session)
            session.attendance_notified = True
            session.save(update_fields=["attendance_notified"])
            print(f"✅ Attendance notification sent for session {session.id}")


def start():
    scheduler = BackgroundScheduler()
    scheduler.add_jobstore(DjangoJobStore(), "default")
    scheduler.add_job(check_sessions, "interval", minutes=5, name="check_sessions", replace_existing=True,misfire_grace_time=30)
    scheduler.start()
    print("✅ APScheduler started...")
