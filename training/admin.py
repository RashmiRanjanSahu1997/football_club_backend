from django.contrib import admin
from .models import TrainingPlan,Attendance,PlayerSessionRegistration,TrainingSession
# Register your models here.
# mod = [TrainingPlan,TrainingSession,Attendance,PlayerSessionRegistration,Venue]

admin.site.register(TrainingPlan)
admin.site.register(TrainingSession)
admin.site.register(Attendance)
admin.site.register(PlayerSessionRegistration)
