from django.contrib import admin

# Register your models here.
from .models import Facility,FacilityBooking

admin.site.register(Facility)
admin.site.register(FacilityBooking)
