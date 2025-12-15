# notification/utils.py
from .models import Notification
from user.models import User

def send_notification(user, title, message, notification_type='general', related_url=None, metadata=None):
    """
    Enhanced notification sender with metadata support
    """
    notification = Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        related_url=related_url,
        metadata=metadata or {}
    )
    return notification