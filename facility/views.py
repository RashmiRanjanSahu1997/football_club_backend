from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Facility, FacilityBooking
from .serializers import FacilitySerializer, FacilityBookingSerializer
from .permissions import FacilityPermission
from zoneinfo import ZoneInfo  # Python 3.9+
from django.db.models import Case, When, Value, IntegerField
from django.utils import timezone


from notification.services import (
    notify_facility_added, notify_facility_deleted,
    notify_facility_edited, notify_facility_reserved
)
from datetime import timedelta, datetime

class FacilityViewSet(viewsets.ModelViewSet):
    queryset = Facility.objects.all()
    serializer_class = FacilitySerializer
    permission_classes = (IsAuthenticated, FacilityPermission)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        return Response(
            {"message": "Facility fetched successfully.", "data": response.data},
            status=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"message": "Facility details fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        facility = serializer.save()
        notify_facility_added(facility, added_by=request.user)
        return Response(
            {"message": "Facility created successfully.", "data":FacilitySerializer(facility, context={"request": request}).data },
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        old_name, old_loc,old_totalarea,old_opening,old_close,old_img = instance.name, instance.location,instance.total_area,instance.opening_time,instance.closing_time,instance.photo
        serializer = self.get_serializer(instance, data=request.data, partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
 
        changed_fields = []
 
        if old_name != updated.name:
            changed_fields.append("name")
        if old_loc != updated.location:
            changed_fields.append("location")
        if old_totalarea != updated.total_area:
            changed_fields.append("total area")
        if old_opening != updated.opening_time:
            changed_fields.append("opening time")
        if old_close != updated.closing_time:
            changed_fields.append("closing time")
        if old_img != updated.photo:
            changed_fields.append("photo")
 
        if changed_fields:
            notify_facility_edited(updated, edited_by=request.user, field_name=", ".join(changed_fields))
 
 
        return Response(
            {"message": "Facility updated successfully.", "data": FacilitySerializer(updated).data},
            status=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        facility_name = instance.name
        instance.delete()
        notify_facility_deleted(facility_name, deleted_by=request.user)
        return Response(
            {"message": f"Facility {facility_name} deleted successfully."},
            status=status.HTTP_200_OK,
        )

    # ----------- Extra Endpoints -----------

    @action(detail=True, methods=['get'])
    def reserved_dates(self, request, pk=None):
        facility = self.get_object()
        from_date = request.query_params.get('from')
        to_date = request.query_params.get('to')

        qs = facility.bookings.all()
        if from_date:
            qs = qs.filter(date__gte=from_date)
        if to_date:
            qs = qs.filter(date__lte=to_date)

        dates = sorted({b.date.isoformat() for b in qs})
        return Response(
            {"message": "Reserved dates fetched successfully.", "data": dates},
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=['get'])
    def available_slots(self, request, pk=None):
        facility = self.get_object()
        date_str = request.query_params.get('date')
        if not date_str:
            return Response(
                {"message": "date is required (YYYY-MM-DD)"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Parse date
        try:
            req_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"message": "Invalid date format. Use YYYY-MM-DD"},
                status=status.HTTP_400_BAD_REQUEST
            )

        start, end = facility.opening_time, facility.closing_time

        # ✅ If requested date is today, adjust start to next 30-min interval
        today = datetime.now().date()
        if req_date == today:
            current_time = datetime.now().time()

            if current_time >= end:
                return Response(
                    {"message": "No available slots for the remaining day.", "data": []},
                    status=status.HTTP_200_OK
                )

            local_tz = ZoneInfo("Asia/Kolkata")  # change as needed
            now_dt = datetime.now(local_tz)
            minutes = now_dt.minute

            # Round to next 30-min slot
            if minutes < 30:
                rounded_minutes = 30
                new_hour = now_dt.hour
            else:
                rounded_minutes = 0
                new_hour = now_dt.hour + 1

            new_start_dt = now_dt.replace(hour=new_hour, minute=rounded_minutes, second=0, microsecond=0)
            start = new_start_dt.time()

            if start >= end:
                return Response(
                    {"message": "No available slots for the remaining day.", "data": []},
                    status=status.HTTP_200_OK
                )

        bookings = FacilityBooking.objects.filter(facility=facility, date=req_date).order_by("start_time")
        free_slots = []

        if not bookings:
            free_slots.append({"start": start.strftime("%H:%M:%S"), "end": end.strftime("%H:%M:%S")})
        else:
            cur = start
            for b in bookings:
                if b.is_full_day:
                    return Response(
                        {"message": "No available slots (full day booked).", "data": []},
                        status=status.HTTP_200_OK
                    )
                if cur < b.start_time:
                    free_slots.append({"start": cur.strftime("%H:%M:%S"), "end": b.start_time.strftime("%H:%M:%S")})
                if cur < b.end_time:
                    cur = b.end_time
            if cur < end:
                free_slots.append({"start": cur.strftime("%H:%M:%S"), "end": end.strftime("%H:%M:%S")})

        return Response(
            {"message": "Available slots fetched successfully.", "data": free_slots},
            status=status.HTTP_200_OK
        )


    @action(detail=True, methods=['get'])
    def availability_summary(self, request, pk=None):
        facility = self.get_object()
        from_date = request.query_params.get("from")
        to_date = request.query_params.get("to")

        if not from_date or not to_date:
            return Response(
                {"message": "from and to dates are required (YYYY-MM-DD)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            from_dt = datetime.strptime(from_date, "%Y-%m-%d").date()
            to_dt = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"message": "Invalid date format. Use YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if from_dt > to_dt:
            return Response(
                {"message": "from date must be before to date."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        qs = FacilityBooking.objects.filter(
            facility=facility, date__range=[from_dt, to_dt]
        )

        fully_booked = set()
        partially_booked = set()

        opening_time = facility.opening_time
        closing_time = facility.closing_time

        # Group bookings by date
        bookings_by_date = {}
        for b in qs:
            bookings_by_date.setdefault(b.date, []).append(b)

        for date, bookings in bookings_by_date.items():
            if any(b.is_full_day for b in bookings):
                fully_booked.add(date)
            else:
                # Sort by start_time
                bookings = sorted(bookings, key=lambda x: x.start_time)
                merged = []
                for b in bookings:
                    if not merged:
                        merged.append([b.start_time, b.end_time])
                    else:
                        last = merged[-1]
                        if b.start_time <= last[1]:  # overlapping or continuous
                            last[1] = max(last[1], b.end_time)
                        else:
                            merged.append([b.start_time, b.end_time])

                # Check if merged intervals cover entire opening-closing time
                if len(merged) == 1 and merged[0][0] <= opening_time and merged[0][1] >= closing_time:
                    fully_booked.add(date)
                else:
                    # Check if all intervals combined cover opening to closing
                    if merged[0][0] <= opening_time and merged[-1][1] >= closing_time:
                        total_covered = True
                        for i in range(len(merged) - 1):
                            if merged[i][1] < merged[i + 1][0]:
                                total_covered = False
                                break
                        if total_covered:
                            fully_booked.add(date)
                        else:
                            partially_booked.add(date)
                    else:
                        partially_booked.add(date)

        return Response(
            {
                "message": "Availability summary fetched successfully.",
                "data": {
                    "fully_booked": sorted([d.isoformat() for d in fully_booked]),
                    "partially_booked": sorted([d.isoformat() for d in partially_booked]),
                },
            },
            status=status.HTTP_200_OK,
        )


class FacilityBookingViewSet(viewsets.ModelViewSet):
    queryset = FacilityBooking.objects.select_related("facility", "booked_by").all()
    serializer_class = FacilityBookingSerializer
    permission_classes = [IsAuthenticated, FacilityPermission]

    def get_queryset(self):
        # ✅ Use Asia/Kolkata timezone for consistent time comparisons
        local_tz = ZoneInfo("Asia/Kolkata")
        kolkata_now = datetime.now(local_tz)
        today = kolkata_now.date()
        now_time = kolkata_now.time()

        return (
            FacilityBooking.objects
            .select_related("facility", "booked_by")
            .annotate(
                custom_order=Case(
                    # 🔹 Today future sessions → highest priority
                    When(date=today, start_time__gt=now_time, then=Value(0)),
                    # 🔹 Future dates
                    When(date__gt=today, then=Value(1)),
                    # 🔹 Today past/ongoing sessions
                    When(date=today, end_time__lte=now_time, then=Value(2)),
                    When(date=today, start_time__lte=now_time, end_time__gte=now_time, then=Value(2)),
                    # 🔹 Past dates
                    When(date__lt=today, then=Value(3)),
                    output_field=IntegerField(),
                )
            )
            .order_by("custom_order", "date", "start_time")
        )
    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())


        user = request.user
        role = getattr(user, "role", None)

        # ✅ Apply role-based condition
        if role not in ["admin"]:
            qs = qs.filter(booked_by=user)  # others see only their own bookings

        page = self.paginate_queryset(qs)
        serializer = self.get_serializer(page or qs, many=True, context={"request": request})

        if page is not None:
            # serializer = self.get_serializer(page, many=True)
            paginated = self.get_paginated_response(serializer.data)
            return Response(
                {
                    "message": "Facility bookings fetched successfully.",
                    "data": paginated.data  # ✅ wrap pagination inside "data"
                },
                status=status.HTTP_200_OK,
            )
        #     return self.get_paginated_response(serializer.data)

        return Response(
            {"message": "Facility bookings fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"message": "Facility booking details fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        date = serializer.validated_data["date"]
        facility = serializer.validated_data["facility"]

        if serializer.validated_data.get("is_full_day"):
            if FacilityBooking.objects.filter(facility=facility, date=date).exists():
                return Response(
                    {"message": "This facility is already booked (full or partial)."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if FacilityBooking.objects.filter(facility=facility, date=date, is_full_day=True).exists():
                return Response(
                    {"message": "This facility is booked for the full day."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        booking = serializer.save(booked_by=request.user)
        notify_facility_reserved(booking, reserved_by=request.user)

        return Response(
            {"message": "Facility booked successfully.", "data": FacilityBookingSerializer(booking).data},
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        resp = super().update(request, *args, **kwargs)
        return Response(
            {"message": "Facility booking updated successfully.", "data": resp.data},
            status=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response(
            {"message": f"Facility booking {instance.id} deleted successfully."},
            status=status.HTTP_200_OK,
        )
