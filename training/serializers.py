from rest_framework import serializers

from facility.models import FacilityBooking
from user.models import User
from .models import TrainingSession, TrainingPlan, Attendance, PlayerSessionRegistration
from urllib.parse import urlparse, urlunparse


class TrainingPlanSerializer(serializers.ModelSerializer):
    file_name =serializers.SerializerMethodField()
    file_type = serializers.SerializerMethodField()
    # plan_file = serializers.SerializerMethodField()

    class Meta:
        model = TrainingPlan
        fields = '__all__'

    def to_representation(self, instance):
        """Customize response to show plan_file as full https URL"""
        rep = super().to_representation(instance)
        request = self.context.get("request")
        if instance.plan_file and request:
            url = request.build_absolute_uri(instance.plan_file.url)
            parts = list(urlparse(url))
            parts[0] = "https"  # force https
            rep["plan_file"] = urlunparse(parts)
        return rep

    extra_fields = ["file_name", "file_type"]

    def get_file_name(self, obj):
        """Return only the file name (without path)"""
        if obj.plan_file:
            return obj.plan_file.name.split("/")[-1]   # e.g. "plan.pdf"
        return None
    
    def get_file_type(self, obj):
        """Return file extension (e.g. pdf, jpg, png)"""
        if obj.plan_file:
            return obj.plan_file.name.split(".")[-1].lower()
        return None

# NEW SERIALIZER: For player session registration
class PlayerSessionRegistrationSerializer(serializers.ModelSerializer):
    player_name = serializers.CharField(source='player.full_name', read_only=True)
    attendance_status = serializers.SerializerMethodField()
    class Meta:
        model = PlayerSessionRegistration
        fields = '__all__'

    def get_attendance_status(self, obj):
        try:
            record = Attendance.objects.get(training_session=obj.training_session, participant=obj.player)
            return record.status   # "P" or "A"
        except Attendance.DoesNotExist:
            return None


class TrainingSessionSerializer(serializers.ModelSerializer):
    assigned_coach_name = serializers.CharField(source="assigned_coach.full_name", read_only=True)
    field_name = serializers.CharField(source="fields.name", read_only=True)
    button_status = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True)
    class Meta:
        model = TrainingSession
        fields = "__all__"
        read_only_fields = ["created_by"]

    def create(self, validated_data):
        # inject request.user automatically
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user
        return super().create(validated_data)
    
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['assigned_coach_name'] = instance.assigned_coach.full_name if instance.assigned_coach else None
        representation['field_name'] = instance.fields.name if instance.fields else None
        return representation
    
    def get_button_status(self, obj):
        
        request = self.context.get("request")
        if not request or not hasattr(request, "user"):
            return None
        user = request.user
        if not user.is_authenticated or user.role != "player":
            return None

        # Check if registered
        registered = PlayerSessionRegistration.objects.filter(training_session=obj, player=user).exists()
        if not registered:
            return "Join"

        # Check attendance
        try:
            record = Attendance.objects.get(training_session=obj, participant=user)
            if record.status == "P":
                return "Attended"
            elif record.status == "A":
                return "Missed"
        except Attendance.DoesNotExist:
            return "Joined"   # registered but not yet marked

    def validate(self, attrs):
        facility = attrs.get("fields")
        date = attrs.get("date")
        time_from = attrs.get("time_from")
        time_to = attrs.get("time_to")

        if facility and date:
            # Check that facility has a booking on that date
            bookings = FacilityBooking.objects.filter(facility=facility, date=date)
            if not bookings.exists():
                raise serializers.ValidationError(
                    {"date": f"This facility is not booked on {date}."}
                )

            # If time chosen, check that it matches a booking slot
            if time_from and time_to:
                valid_slot = False
                for b in bookings:
                    if b.is_full_day:
                        valid_slot = True
                        break
                    if b.start_time <= time_from and b.end_time >= time_to:
                        valid_slot = True
                        break
                if not valid_slot:
                    raise serializers.ValidationError(
                        {"time": "Selected time does not match any booked slot for this facility/date."}
                    )

        return attrs

    def get_is_registered(self, obj):
        """Check if current user is registered for this session"""
        user = self.context.get('request').user if self.context.get('request') else None
        if user and user.is_authenticated:
            return PlayerSessionRegistration.objects.filter(
                training_session=obj, 
                player=user
            ).exists()
        return False
    
    def get_attendance_status(self, obj):
        """Get attendance status for current user"""
        user = self.context.get('request').user if self.context.get('request') else None
        if user and user.is_authenticated:
            try:
                attendance = Attendance.objects.get(training_session=obj, participant=user)
                return attendance.status
            except Attendance.DoesNotExist:
                return None
        return None


class AttendanceSerializer(serializers.ModelSerializer):
    participant_name = serializers.CharField(source='participant.get_full_name', read_only=True)
    participant_photo = serializers.ImageField(source='participant.profile_photo', read_only=True)

    class Meta:
        model = Attendance
        fields = '__all__'


class CoachSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "mobile_number", "profile_photo", "team", "date_of_birth", "gender"]

