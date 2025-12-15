from rest_framework.permissions import BasePermission, SAFE_METHODS

class ApparelPermission(BasePermission):
    """
    View is required to see anything. Create/Edit/Delete are gated separately.
    """
    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated and hasattr(u, "permissions")):
            return False
        p = u.permissions
        # Listing / reading
        if request.method in SAFE_METHODS:
            return p.apparel_view

        # Creating apparel (inventory)
        if view.basename == "apparels":
            if request.method == "POST":
                return p.apparel_view and p.apparel_create_add_apparel
            if request.method in ("PUT", "PATCH"):
                return p.apparel_view and p.apparel_edit
            if request.method == "DELETE":
                return p.apparel_view and p.apparel_delete

        # Requests / Deliveries
        if view.basename == "apparels-requests":
            if request.method == "POST":
                # Players can create requests; staff can create deliveries
                return p.apparel_view and (p.apparel_requested or p.apparel_create_delivery)
            return p.apparel_view
        return False

    def has_object_permission(self, request, view, obj):
        u = request.user
        p = u.permissions
        if request.method in SAFE_METHODS:
            return p.apparel_view
        if view.basename == "apparels":
            if request.method in ("PUT", "PATCH"):
                return p.apparel_view and p.apparel_edit
            if request.method == "DELETE":
                return p.apparel_view and p.apparel_delete
        if view.basename == "apparels-requests":
            if request.method in ("PUT", "PATCH"):
                # Edit requests/deliveries
                return p.apparel_view and (p.apparel_requested or p.apparel_create_delivery or p.apparel_edit)
            if request.method == "DELETE":
                return p.apparel_view and p.apparel_delete
        return False