from django.shortcuts import render
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apparel.permissions import ApparelPermission
from .models import Apparel, ApparelRequest,ApparelSize
from .serializers import ApparelCreateSerializer, ApparelSerializer, ApparelRequestSerializer,ApparelSizeSerializer, ApparelUpdateSerializer
from rest_framework.decorators import action
from django.db.models import F
from notification.services import (
    notify_new_apparel,
    notify_apparel_updated,
    notify_apparel_deleted,
    notify_new_apparel_request,
    notify_apparel_delivered,
)

class ApparelViewSet(viewsets.ModelViewSet):
    # queryset = Apparel.objects.all()
    serializer_class = ApparelSerializer
    # serializer_class = ApparelSerializer
    permission_classes = [IsAuthenticated, ApparelPermission]
    queryset = Apparel.objects.prefetch_related("sizes")
    # serializer_class = ApparelSerializer
    # def get_serializer_class(self):
    #     if self.action == "create":
    #         return ApparelCreateSerializer
    #     return ApparelSerializer
    
    def get_serializer_class(self):
        if self.action == "create":
            return ApparelCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return ApparelUpdateSerializer
        return ApparelSerializer
    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        return Response(
            {"message": "Apparels fetched successfully.", "data": response.data},
            status=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"message": "Apparel details fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )
    
    def create(self, request, *args, **kwargs):
        serializer = ApparelCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        apparel = serializer.save()
        notify_new_apparel(apparel, added_by=request.user)
        return Response(
            {
                "message": "Apparel created successfully.",
                "data": ApparelSerializer(apparel, context={"request": request}).data,
            },
            status=201,
            )
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        old_data = {f: getattr(instance, f) for f in ["name", "photo"]}

        # snapshot size/qty before update
        old_sizes = {
            s.size: s.quantity for s in instance.sizes.all()
        }

        response = super().update(request, *args, **kwargs)
        instance.refresh_from_db()

        # compare fields
        changed_fields = [
            f for f, old_val in old_data.items()
            if getattr(instance, f) != old_val
        ]

        # compare sizes/quantities
        new_sizes = {
            s.size: s.quantity for s in instance.sizes.all()
        }
        for size, old_qty in old_sizes.items():
            new_qty = new_sizes.get(size)
            if new_qty is not None and new_qty != old_qty:
                changed_fields.append(f"quantity ({size})")

        # detect if new size added
        for size in new_sizes:
            if size not in old_sizes:
                changed_fields.append(f"new size {size}")

        if changed_fields:
            notify_apparel_updated(instance, updated_by=request.user, field_names=changed_fields)

        output_serializer = ApparelSerializer(instance, context={"request": request})
        return Response(
            {
                "message": "Apparel updated successfully.",
                "data": output_serializer.data,
            },
            status=status.HTTP_200_OK,
        )
        
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        apparel_name = instance.name
        response = super().destroy(request, *args, **kwargs)
        notify_apparel_deleted(apparel_name, deleted_by=request.user)

        return Response(
            {"message": f"Apparel  {instance.id} deleted successfully."},
            status=status.HTTP_204_NO_CONTENT
        )

from rest_framework.decorators import action

class ApparelRequestViewSet(viewsets.ModelViewSet):
    queryset = ApparelRequest.objects.select_related("apparel", "player_staff").order_by("-created_at")
    serializer_class = ApparelRequestSerializer
    permission_classes = [IsAuthenticated,ApparelPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        u = self.request.user
        if getattr(u, "role", None) == "player":
            qs = qs.filter(player_staff=u)
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        return Response(
            {"message": "Apparel requests fetched successfully.", "data": response.data},
            status=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"message": "Apparel request details fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        apparel = serializer.validated_data["apparel"]
        size = serializer.validated_data["size"]
        qty = serializer.validated_data["quantity"]

        # ✅ Validate stock BEFORE creating
        if serializer.validated_data.get("status") == "delivered":
            variant = ApparelSize.objects.select_for_update().filter(
                apparel=apparel, size=size
            ).first()
            if not variant or variant.quantity < qty:
                return Response(
                    {"message": "Not enough stock to confirm delivery"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if serializer.validated_data.get("status") == "requested":
            variant = ApparelSize.objects.select_for_update().filter(
                apparel=apparel, size=size
            ).first()
            if not variant or variant.quantity < qty:
                return Response(
                    {"message": "Not enough stock to confirm Request"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        # Save only after validation
        instance = serializer.save(request_by=request.user)
        # Notify
        notify_new_apparel_request(instance, requested_by=request.user)

        return Response(
            {
                "message": "Apparel request created successfully.",
                "data": self.get_serializer(instance).data,
            },
            status=status.HTTP_201_CREATED,
        )

    # ✅ Custom endpoint → requested apparels
     
    # ✅ Custom endpoint → requested apparels
    @action(detail=False, methods=["get"], url_path="requested")
    def requested_apparels(self, request):
        qs = self.get_queryset().filter(status="requested")
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated = self.get_paginated_response(serializer.data)
            return Response(
                {
                    "message": "Requested apparels fetched.",
                    "data": paginated.data  # ✅ wrap pagination inside "data"
                },
                status=status.HTTP_200_OK,
            )

        serializer = self.get_serializer(qs, many=True)
        return Response(
            {"message": "Requested apparels fetched.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="delivered")
    def delivered_apparels(self, request):
        qs = self.get_queryset().filter(status="delivered")
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated = self.get_paginated_response(serializer.data)
            return Response(
                {
                    "message": "Delivered apparels fetched.",
                    "data": paginated.data  # ✅ consistent wrapper
                },
                status=status.HTTP_200_OK,
            )

        serializer = self.get_serializer(qs, many=True)
        return Response(
            {"message": "Delivered apparels fetched.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )


    @transaction.atomic
    def update(self, request, *args, **kwargs):
        instance = self.get_object()

        new_status = request.data.get("status", instance.status)
        new_quantity = int(request.data.get("quantity", instance.quantity))
        new_size = request.data.get("size", instance.size)

        # Validate stock BEFORE saving
        variant = ApparelSize.objects.select_for_update().filter(
            apparel=instance.apparel, size=new_size
        ).first()
        if not variant:
            return Response(
                {"message": f"Size '{new_size}' not found for apparel '{instance.apparel.name}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if instance.status != "delivered" and new_status == "delivered":
            if variant.quantity < new_quantity:
                return Response(
                    {"message": "Not enough stock to confirm delivery"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # ✅ Now safe to save
        resp = super().update(request, *args, **kwargs)

        instance.refresh_from_db()
        if instance.status == "delivered":
            ApparelSize.objects.filter(pk=variant.pk).update(
                quantity=F("quantity") - instance.quantity
            )
            notify_apparel_delivered(instance, delivered_by=request.user)

        return Response(
            {"message": "Apparel request updated successfully.", "data": resp.data},
            status=resp.status_code,
        )



    # Optional “Confirm Delivery” action (if you use it)
    @transaction.atomic
    def confirm_delivery(self, request, pk=None):
        instance = self.get_object()
        if instance.status == "delivered":
            return Response({"detail": "Already delivered."}, status=200)

        variant = ApparelSize.objects.select_for_update().filter(
            apparel=instance.apparel, size=instance.size
        ).first()
        if not variant:
            return Response(
                {"message": f"Size '{instance.size}' not found for apparel '{instance.apparel.name}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if variant.quantity < instance.quantity:
            return Response({"message": "Not enough stock"}, status=400)

        instance.status = "delivered"
        instance.save(update_fields=["status", "updated_at"])
        ApparelSize.objects.filter(pk=variant.pk).update(
            quantity=F("quantity") - instance.quantity
        )
        notify_apparel_delivered(instance, delivered_by=request.user)

        return Response(ApparelRequestSerializer(instance).data, status=200)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response(
            {"message": f"Apparel request {instance.id} deleted successfully."},
            status=status.HTTP_204_NO_CONTENT
        )