# football_club/firebase_config.py
import firebase_admin
from firebase_admin import credentials, messaging
import os
from django.conf import settings

firebase_app = None

def init_firebase():
    global firebase_app
    if not firebase_app:
        cred_path = os.path.join(settings.BASE_DIR, "firebase/serviceAccountKey.json")
        cred = credentials.Certificate(cred_path)
        firebase_app = firebase_admin.initialize_app(cred)
    return firebase_app

def send_push_notification(token, title, body, data=None):
    init_firebase()
    message = messaging.Message(
        notification=messaging.Notification(
            title=title,
            body=body,
        ),
        data=data or {},
        token=token,
    )
    response = messaging.send(message)
    return response
