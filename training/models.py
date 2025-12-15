from django.db import models
from django.conf import settings
from user.models import User,TimeStampedUUIDModel
from facility.models import Facility

class TrainingSession(TimeStampedUUIDModel):
    CATEGORY_CHOICES = [
        ('U6-Senior', 'U6 - Senior Team'),
        ('U6-Reserve', 'U6 - Reserve Team'),
        ('U6-Academy', 'U6 - Academy Team'),
        ('U6-Trial', 'U6 - Trial Players'),
        ('U6-Goalkeeper', 'U6 - Goalkeepers Only'),
        
        ('U8-Senior', 'U8 - Senior Team'),
        ('U8-Reserve', 'U8 - Reserve Team'),
        ('U8-Academy', 'U8 - Academy Team'),
        ('U8-Trial', 'U8 - Trial Players'),
        ('U8-Goalkeeper', 'U8 - Goalkeepers Only'),
        
        ('U10-Senior', 'U10 - Senior Team'),
        ('U10-Reserve', 'U10 - Reserve Team'),
        ('U10-Academy', 'U10 - Academy Team'),
        ('U10-Trial', 'U10 - Trial Players'),
        ('U10-Goalkeeper', 'U10 - Goalkeepers Only'),
        
        ('U12-Senior', 'U12 - Senior Team'),
        ('U12-Reserve', 'U12 - Reserve Team'),
        ('U12-Academy', 'U12 - Academy Team'),
        ('U12-Trial', 'U12 - Trial Players'),
        ('U12-Goalkeeper', 'U12 - Goalkeepers Only'),
        
        ('U14-Senior', 'U14 - Senior Team'),
        ('U14-Reserve', 'U14 - Reserve Team'),
        ('U14-Academy', 'U14 - Academy Team'),
        ('U14-Trial', 'U14 - Trial Players'),
        ('U14-Goalkeeper', 'U14 - Goalkeepers Only'),
        
        ('U16-Senior', 'U16 - Senior Team'),
        ('U16-Reserve', 'U16 - Reserve Team'),
        ('U16-Academy', 'U16 - Academy Team'),
        ('U16-Trial', 'U16 - Trial Players'),
        ('U16-Goalkeeper', 'U16 - Goalkeepers Only'),
        
        ('U18-Senior', 'U18 - Senior Team'),
        ('U18-Reserve', 'U18 - Reserve Team'),
        ('U18-Academy', 'U18 - Academy Team'),
        ('U18-Trial', 'U18 - Trial Players'),
        ('U18-Goalkeeper', 'U18 - Goalkeepers Only'),
        
        ('U21-Senior', 'U21 - Senior Team'),
        ('U21-Reserve', 'U21 - Reserve Team'),
        ('U21-Academy', 'U21 - Academy Team'),
        ('U21-Trial', 'U21 - Trial Players'),
        ('U21-Goalkeeper', 'U21 - Goalkeepers Only'),
       
    ]
    date = models.DateField()
    time_from = models.TimeField()
    time_to = models.TimeField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    assigned_coach = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='coach_sessions')
    fields = models.ForeignKey(Facility, on_delete=models.SET_NULL, null=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_sessions"
    )
    attendance_notified = models.BooleanField(default=False)


    def __str__(self):
        return f"{self.category} - {self.date} ({self.time_from}-{self.time_to})"


class TrainingPlan(TimeStampedUUIDModel):
    training_session = models.OneToOneField(TrainingSession, on_delete=models.CASCADE, related_name='plan')
    plan_file = models.FileField(upload_to='training_plans/', null=True, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"Plan for {self.training_session}"
    
# NEW MODEL: Player Session Registration for Join functionality
class PlayerSessionRegistration(TimeStampedUUIDModel):
    """Track when players register their intention to join a session"""
    training_session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name='registrations')
    player = models.ForeignKey(User, on_delete=models.CASCADE)
    registered_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('training_session', 'player')

    def __str__(self):
        return f"{self.player} registered for {self.training_session}"



class Attendance(TimeStampedUUIDModel):
    STATUS_CHOICES = [
        ('P', 'Present'),
        ('A', 'Absent'),
    ]
    training_session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name='attendance_records')
    participant = models.ForeignKey(User, on_delete=models.CASCADE)
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default='A')

    class Meta:
        unique_together = ('training_session', 'participant')

    def __str__(self):
        return f"{self.participant} - {self.training_session} - {self.status}"
