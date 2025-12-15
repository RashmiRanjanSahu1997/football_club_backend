from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from .models import Notification
from .serializers import NotificationSerializer
from football_club.firebase_config import send_push_notification

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipients=self.request.user).order_by("-created_at")
    
    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        return Response(
            {"message": "Notifications fetched successfully.", "data": response.data},
            status=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(
            {"message": "Notification details fetched successfully.", "data": serializer.data},
            status=status.HTTP_200_OK,
        )
    @action(detail=False, methods=["post"])
    def mark_selected_read(self, request):
        ids = request.data.get("ids", [])
        qs = self.get_queryset().filter(id__in=ids)
        updated = qs.update(is_read=True)
        return Response({"message": f"{updated} notifications marked as read."})

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        qs = self.get_queryset().filter(is_read=False)
        qs.update(is_read=True)
        return Response({"message": f"{qs.count()} notifications marked as read."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def mark_as_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save()
        return Response({"message": "Notification marked as read."}, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=["post"], url_path="test-push")
    def test_push(self, request):
        """
        Send a test push notification using FCM.
        Body Example:
        {
            "token": "<device_fcm_token>",
            "title": "Test Title",
            "body": "Hello from Football Club"
        }
        """
        token = request.user.fcm_token

        print(token,'hhhhhhhhhhhhhhhhhhhhhh')
        title = request.data.get("title", "Test Notification")
        body = request.data.get("body", "This is a test push from backend.")

        if not token:
            return Response({"message": "FCM token is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            response = send_push_notification(token, title, body)
            return Response({"message": "Push notification sent successfully.", "response": response}, status=200)
        except Exception as e:
            return Response({"message": f"Failed to send push: {str(e)}"}, status=500)

