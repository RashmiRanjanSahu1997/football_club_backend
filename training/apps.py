import os
from django.apps import AppConfig
import threading
 
scheduler_started = False
 
class TrainingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'training'
 
    def ready(self):
        global scheduler_started
        if os.environ.get('RUN_MAIN') and not scheduler_started:
            scheduler_started = True
            threading.Thread(target=self.start_scheduler, daemon=True).start()
 
    def start_scheduler(self):
        import time
        time.sleep(10)
        from .scheduler import start
        print("✅ Starting APScheduler after delay...")
        start()