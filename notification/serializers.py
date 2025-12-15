from rest_framework import serializers
from .models import Notification

class NotificationSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "title", "message", "module", "actor", "created_at", "is_read"]

    def get_actor(self, obj):
        if obj.actor:
            photo_url = None
            if obj.actor.profile_photo:
                url = self.context["request"].build_absolute_uri(obj.actor.profile_photo.url)
                # force https
                photo_url = url.replace("http://", "https://")
            return {
                "id": str(obj.actor.id),
                "full_name": obj.actor.full_name or obj.actor.email,
                "role": obj.actor.role,
                "profile_photo": photo_url,
            }
        return None

