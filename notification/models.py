from django.db import models
from django.conf import settings
from user.models import TimeStampedUUIDModel,User
class Notification(TimeStampedUUIDModel):
    MODULE_CHOICES = [
        ("user", "User Management"),
        ("apparel", "Apparel Management"),
        ("facility", "Facility Management"),
        ("training", "Training Management"),
    ]

    title = models.CharField(max_length=255)
    message = models.TextField()
    module = models.CharField(max_length=50, choices=MODULE_CHOICES)

    # Who triggered the notification
    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notifications_sent"
    )

    # Who receives the notification
    recipients = models.ManyToManyField(User, related_name="notifications")

    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.title} - by {self.actor.full_name if self.actor else 'System'}"
