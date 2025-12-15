from django.shortcuts import render

# Create your views here.
from rest_framework import viewsets
from facility.models import FacilityBooking
from notification.services import notify_new_training_session, notify_training_plan_added, notify_player_joined, notify_session_attendance
from training.permissions import TrainingPermission
from .models import TrainingSession, TrainingPlan, Attendance,PlayerSessionRegistration
from .serializers import CoachSerializer, TrainingSessionSerializer, TrainingPlanSerializer, AttendanceSerializer,PlayerSessionRegistrationSerializer
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from user.models import User
from rest_framework import generics
from rest_framework import viewsets, status
import datetime
from django.utils.timezone import now
from datetime import timedelta, datetime,time
from zoneinfo import ZoneInfo
from django.utils import timezone
from django.db.models import Case, When, Value, IntegerField
from rest_framework.response import Response
from rest_framework import status
import pytz
 
class CoachListView(generics.ListAPIView):
    serializer_class = CoachSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return User.objects.filter(role=User.Role.COACH)
    
class TrainingSessionViewSet(viewsets.ModelViewSet):
    queryset = TrainingSession.objects.all().order_by('-date')
    serializer_class = TrainingSessionSerializer
    permission_classes = (IsAuthenticated, TrainingPermission)

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
 
        # Get current date and time in Asia/Kolkata timezone
        kolkata_tz = pytz.timezone('Asia/Kolkata')
        kolkata_now = timezone.now().astimezone(kolkata_tz)
        today = kolkata_now.date()
        now_time = kolkata_now.time()
 
        qs = qs.annotate(
            custom_order=Case(
                # Today's upcoming sessions (date is today and time_from > current time)
                When(date=today, time_from__gt=now_time, then=Value(0)),
               
                # Future day sessions (date > today)
                When(date__gt=today, then=Value(1)),
               
                # Ongoing sessions (date is today, started but not ended)
                When(date=today, time_from__lte=now_time, time_to__gt=now_time, then=Value(2)),
               
                # Today's past sessions (date is today and time_to <= current time)
                When(date=today, time_to__lte=now_time, then=Value(3)),
               
                # Past days sessions (date < today)
                When(date__lt=today, then=Value(4)),
               
                default=Value(5),  # fallback for any edge cases
                output_field=IntegerField(),
            )
        ).order_by("custom_order", "date", "time_from")
 
        # ✅ Apply pagination to the annotated queryset
        page = self.paginate_queryset(qs)
        
        if page is not None:
            # If pagination is applied, serialize the paginated data
            serializer = self.get_serializer(page, many=True)
            paginated_response = self.get_paginated_response(serializer.data)
            
            # Wrap the paginated response in your custom format
            return Response(
                {
                    "message": "Training sessions fetched successfully.",
                    "data": paginated_response.data  # This contains pagination metadata + results
                },
                status=status.HTTP_200_OK,
            )
        
        # If no pagination is configured, serialize the entire queryset
        serializer = self.get_serializer(qs, many=True)
        return Response(
            {"message": "Training sessions fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        facility = validated["fields"]
        date = validated["date"]
        time_from = validated.get("time_from")
        time_to = validated.get("time_to")
        if time_from >= time_to:
            return Response(
                {
                    "message": "Invalid time range",
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        duplicate = TrainingSession.objects.filter(
            date=date,
            time_from=time_from,
            time_to=time_to,
            fields=facility
        )
        if duplicate.exists():
            return Response(
                {
                    "message": "A session with the same date, time and facility already exists. "
                    
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        overlapping = TrainingSession.objects.filter(
            date=date,
            fields=facility
        ).exclude(id=self.kwargs.get('pk'))  # Exclude current if updating
 
        for session in overlapping:
            if not (time_to <= session.time_from or time_from >= session.time_to):
                return Response(
                    {
                        "message": "Overlapping Training session exists",
                        "details": (
                            f"Another session exists from {session.time_from} to {session.time_to} "
                            f"on {date} at this facility. Please choose a different time."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
        # ✅ Check facility bookings
        bookings = FacilityBooking.objects.filter(facility=facility, date=date)

        if not bookings.exists():
            return Response(
                {"message": "You must first book this facility on the selected date before scheduling training."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Allow if full-day booking exists
        if bookings.filter(is_full_day=True).exists():
            pass  # OK, skip time validation
        else:
            # validate time range is within booked slots
            valid = False
            for b in bookings:
                if b.start_time <= time_from and b.end_time >= time_to:
                    valid = True
                    break
            if not valid:
                return Response(
                    {"message": "Chosen time is outside of booked slots for this facility."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # training = serializer.save()
        training = serializer.save(created_by=request.user)
        notify_new_training_session(training, created_by=request.user)
        return Response(
            {"message": "Training session created successfully.", "data": TrainingSessionSerializer(training).data},
            status=status.HTTP_201_CREATED
        )

    def get_queryset(self):
        qs = super().get_queryset().select_related("assigned_coach")

        # filters from query params
        date = self.request.query_params.get("date")
        date_from = self.request.query_params.get("from")
        date_to = self.request.query_params.get("to")
        category = self.request.query_params.get("category")
        coach = self.request.query_params.get("coach")
        upcoming = self.request.query_params.get("upcoming")

        if date:
            qs = qs.filter(date=date)
        if date_from and date_to:
            qs = qs.filter(date__gte=date_from, date__lte=date_to)
        if category:
            qs = qs.filter(category=category)
        if coach:
            qs = qs.filter(assigned_coach_id=coach)

        if upcoming in ("true", "1", "True"):
            from django.utils.timezone import now
            today = now().date()
            qs = qs.filter(date__gte=today)

        # ✅ Role-based narrowing
        u = self.request.user
        role = getattr(u, "role", None)

        if role in ["admin", "player"]:
            # Admin + Players → see all sessions
            return qs.order_by("date", "time_from")
        elif role == "coach":
            # Coaches → only their sessions
            return qs.filter(created_by=u).order_by("date", "time_from")
        else:
            # Other roles (staff/logistics etc.) → restrict to their created sessions
            return qs.filter(created_by=u).order_by("date", "time_from")


    @action(detail=True, methods=['post'])
    def add_plan(self, request, pk=None):
        session = self.get_object()
        serializer = TrainingPlanSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            plan = serializer.save(training_session=session)
            # 🔔 Notify admins + players
            notify_training_plan_added(session, uploaded_by=request.user)
            return Response({"message": "Added Plan successfully."}, status=status.HTTP_200_OK)

        return Response({"message": "Training plan with this training session already exist."}, status=status.HTTP_400_BAD_REQUEST)
    
     # NEW ACTION: Join/Leave session functionality
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def join_session(self, request, pk=None):
        session = self.get_object()
        user = request.user

        try:
            registration = PlayerSessionRegistration.objects.get(
                training_session=session,
                player=user
            )
            registration.delete()
            return Response({
                'message': 'Successfully left the session',
                'is_registered': False
            })
        except PlayerSessionRegistration.DoesNotExist:
            registration = PlayerSessionRegistration.objects.create(
                training_session=session,
                player=user
            )
            # 🔔 Notify coach + player confirmation
            notify_player_joined(session, user)
            return Response({
                'message': 'Successfully joined the session',
                'is_registered': True
            },status=status.HTTP_200_OK)
        
    @action(detail=False, methods=["get"], url_path="available-facilities")
    def available_facilities(self, request):
        bookings = FacilityBooking.objects.filter(booked_by=request.user).select_related("facility")
        if not bookings.exists():
            return Response(
                {"message": "No Facilities are booked. Please book one in the Facility.", "data": []},
                status=status.HTTP_400_BAD_REQUEST
            )
        facilities = {b.facility.id: b.facility.name for b in bookings}
        data = [{"id": fid, "name": name} for fid, name in facilities.items()]
        return Response({"message": "Facilities fetched successfully.", "data": data}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="available-dates")
    def available_dates(self, request):
        facility_id = request.query_params.get("facility")
        if not facility_id:
            return Response({"message": "facility is required."}, status=status.HTTP_400_BAD_REQUEST)

        bookings = FacilityBooking.objects.filter(facility_id=facility_id, booked_by=request.user)
        if not bookings.exists():
            return Response(
                {"message": "No bookings found for this facility.", "data": []},
                status=status.HTTP_400_BAD_REQUEST
            )
        dates = sorted({b.date.isoformat() for b in bookings})
        return Response({"message": "Dates fetched successfully.", "data": dates}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="available-times")
    def available_times(self, request):
        facility_id = request.query_params.get("facility")
        date = request.query_params.get("date")
        if not facility_id or not date:
            return Response({"message": "facility and date are required."}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Get facility booking
        bookings = FacilityBooking.objects.filter(
            facility=facility_id, date=date, booked_by=request.user
        ).order_by("start_time")

        if not bookings.exists():
            return Response(
                {"message": "No bookings found for this facility on the given date.", "data": []},
                status=status.HTTP_400_BAD_REQUEST,
            )
        req_date = datetime.strptime(date, "%Y-%m-%d").date()
        local_tz = ZoneInfo("Asia/Kolkata")  # change as needed
        now_dt = datetime.now(local_tz)
        minutes = now_dt.minute
        today = datetime.now().date()

        # Round to next 30-min slot
        if minutes < 30:
            rounded_minutes = 30
            new_hour = now_dt.hour
        else:
            rounded_minutes = 0
            new_hour = now_dt.hour + 1

        new_start_dt = now_dt.replace(hour=new_hour, minute=rounded_minutes, second=0, microsecond=0)
        start = new_start_dt.time()
        
        slots = []
        for b in bookings:
            if b.is_full_day:
                # if full day booking, start with whole day
                cur_start = b.start_time or time(0, 0, 0)
                cur_end   = b.closing_time or time(23, 59, 59)
            else:
                cur_start, cur_end = b.start_time, b.end_time
            if req_date == today and start > cur_start:
                cur_start = start

            # ✅ Get all training sessions for this booking range
            sessions = TrainingSession.objects.filter(
                fields_id=facility_id, date=date,
                time_from__lt=cur_end, time_to__gt=cur_start
            ).order_by("time_from")

            pointer = cur_start
            for s in sessions:
                # gap before this session
                if pointer < s.time_from:
                    slots.append({
                        "start": pointer,
                        "end": s.time_from,
                        "label": f"{pointer} - {s.time_from}"
                    })
                # move pointer after session
                pointer = max(pointer, s.time_to)

            # remaining gap after last session
            if pointer < cur_end:
                slots.append({
                    "start": pointer,
                    "end": cur_end,
                    "label": f"{pointer} - {cur_end}"
                })

        return Response(
            {"message": "Available slots fetched successfully.", "data": slots},
            status=status.HTTP_200_OK,
        )


    @action(detail=True, methods=["get"], url_path="plan")
    def get_plan(self, request, pk=None):
        """
        Return training plan for a given session id.
        """
        session = self.get_object()
        if not hasattr(session, "plan"):
            return Response(
                {"message": "No training plan found for this session.", "data": None},
                status=status.HTTP_404_NOT_FOUND,
            )
        
        serializer = TrainingPlanSerializer(session.plan, context={"request": request})
        return Response(
            {"message": "Training plan fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )

class AttendanceViewSet(viewsets.ModelViewSet):
    queryset = Attendance.objects.all()
    serializer_class = AttendanceSerializer
    permission_classes = (IsAuthenticated, TrainingPermission)

    @action(detail=False, methods=['post'])
    def mark_attendance(self, request):
        session_id = request.data.get('training_session')
        participant_id = request.data.get('participant')
        status_val = request.data.get('status')

        # ✅ ensure player registered
        if not PlayerSessionRegistration.objects.filter(training_session_id=session_id, player_id=participant_id).exists():
            return Response({"message": "Player not registered for this session."}, status=status.HTTP_400_BAD_REQUEST)

        record, _ = Attendance.objects.update_or_create(
            training_session_id=session_id,
            participant_id=participant_id,
            defaults={"status": status_val}
        )
        return Response({"message": "Attendance updated", "status": record.status}, status=status.HTTP_200_OK)


    @action(detail=False, methods=["get"])
    def for_session(self, request):
        """Return attendance records for a given session_id"""
        session_id = request.query_params.get("training_session")
        if not session_id:
            return Response({"message": "training_session is required"}, status=status.HTTP_400_BAD_REQUEST)
        # qs = self.get_queryset().select_related("participant").filter(training_session_id=session_id)

        registrations = PlayerSessionRegistration.objects.filter(
            training_session=session_id
        ).select_related("player")

        data = PlayerSessionRegistrationSerializer(
            registrations, many=True, context={"request": request}
        ).data
        return Response({"message": "Attendance updated","data":data},status=status.HTTP_200_OK)