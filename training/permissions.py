from rest_framework.permissions import BasePermission, SAFE_METHODS

class TrainingPermission(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated and hasattr(u, "permissions")):
            return False
        p = u.permissions

        # Sessions (list/detail + actions)
        if view.basename == "training_session":
            if request.method in SAFE_METHODS:
                return p.training_view
            if view.action == "create":
                return p.training_view and p.training_create
            if view.action in ("update", "partial_update"):
                return p.training_view and p.training_edit
            if view.action == "destroy":
                return p.training_view and p.training_delete
            # custom actions below
            if view.action in ("add_plan", "join_session", "my_upcoming", "by_date"):
                # add_plan = create/edit; join_session allowed to any authenticated (players)
                if view.action == "add_plan":
                    return p.training_view and p.training_edit
                if view.action == "join_session":
                    return True  # any authenticated player/staff can toggle join
                return p.training_view
            return False

        # Attendance
        if view.basename == "attendance":
            if request.method in SAFE_METHODS:
                return p.training_view
            if view.action == "mark_attendance":
                return p.training_view and p.training_edit
            if request.method == "POST":
                return p.training_view and p.training_create
            if request.method in ("PUT", "PATCH"):
                return p.training_view and p.training_edit
            if request.method == "DELETE":
                return p.training_view and p.training_delete
            return False

        # Venues (used by training)
        if view.basename == "venue":
            if request.method in SAFE_METHODS:
                return p.training_view
            if request.method == "POST":
                return p.training_view and p.training_create
            if request.method in ("PUT", "PATCH"):
                return p.training_view and p.training_edit
            if request.method == "DELETE":
                return p.training_view and p.training_delete
            return False

        return False
