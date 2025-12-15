from django.db import models
from django.conf import settings
from user.models import User,TimeStampedUUIDModel

class Facility(TimeStampedUUIDModel):
    name = models.CharField(max_length=255,unique=True)
    location = models.CharField(max_length=512)
    total_area = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                     help_text="Area in acres (or unit you prefer)")
    photo = models.ImageField(upload_to='facilities/', null=True, blank=True)
    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)
    # created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name



class FacilityBooking(TimeStampedUUIDModel):
    facility = models.ForeignKey(Facility, related_name="bookings", on_delete=models.CASCADE)
    booked_by = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)
    is_full_day = models.BooleanField(default=False)

    class Meta:
        unique_together = ("facility", "date", "start_time", "end_time")

