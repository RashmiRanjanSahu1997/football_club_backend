# permissions.py
from rest_framework.permissions import BasePermission, SAFE_METHODS

class FacilityPermission(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated and hasattr(u, "permissions")):
            return False
        p = u.permissions

        # Facilities (list/detail/create/edit/delete + custom read actions)
        if view.basename == "facility":
            if request.method in SAFE_METHODS:
                return p.facility_view
            if view.action == "create":
                return p.facility_view and p.facility_create_add_facility
            if view.action in ("update", "partial_update"):
                return p.facility_view and p.facility_edit
            if view.action == "destroy":
                return p.facility_view and p.facility_delete
            # custom read actions like reserved_dates / available_slots
            return p.facility_view

        # Time slots (CRUD)
        if view.basename == "facility-timeslot":
            if request.method in SAFE_METHODS:
                return p.facility_view and p.facility_list
            if view.action == "create":
                # creating/maintaining slots treated like managing facilities
                return p.facility_view and p.facility_create_add_facility
            if view.action in ("update", "partial_update"):
                return p.facility_view and p.facility_edit
            if view.action == "destroy":
                return p.facility_view and p.facility_delete
            return False

        # Bookings (list/create/edit/delete)
        if view.basename == "facility-booking":
            if request.method in SAFE_METHODS:
                return p.facility_view and p.facility_bookings
            if view.action == "create":
                # ✅ use the correct field name from your model
                return p.facility_view and p.facility_create_reserve
            if view.action in ("update", "partial_update"):
                return p.facility_view and p.facility_edit
            if view.action == "destroy":
                return p.facility_view and p.facility_delete
            return False

        return False
