from django.db.models.signals import post_save
from django.dispatch import receiver
from user.models import User
from apparel.models import Apparel
from facility.models import FacilityBooking
from training.models import TrainingSession
from .services import notify_new_user, notify_new_apparel, notify_facility_reserved, notify_training_session

# @receiver(post_save, sender=User)
# def user_created_signal(sender, instance, created, **kwargs):
#     if created:
#         notify_new_user(instance, added_by=instance)  # You might need request.user in views

# @receiver(post_save, sender=Apparel)
# def apparel_created_signal(sender, instance, created, **kwargs):
#     if created:
#         # dummy added_by, pass from view normally
#         notify_new_apparel(instance, added_by=instance)

# @receiver(post_save, sender=FacilityBooking)
# def facility_booking_signal(sender, instance, created, **kwargs):
#     if created:
#         notify_facility_reserved(instance.facility, instance.booked_by, instance.date)

# @receiver(post_save, sender=TrainingSession)
# def training_session_signal(sender, instance, created, **kwargs):
#     if created:
#         notify_training_session(instance, created_by=instance.created_by)
