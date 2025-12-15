from rest_framework import serializers
from .models import Facility, FacilityBooking
from django.db.models import Q

from urllib.parse import urlparse, urlunparse


class FacilitySerializer(serializers.ModelSerializer):
    photo_name =serializers.SerializerMethodField()

    class Meta:
        model = Facility
        fields = ('id', 'name', 'location', 'total_area', 'photo',"photo_name",
                  'opening_time', 'closing_time', 'created_at')
    
    def to_representation(self, instance):
        """Always return full https URL for photo"""
        rep = super().to_representation(instance)

        request = self.context.get("request")
        if instance.photo:
            if request:
                url = request.build_absolute_uri(instance.photo.url)
            else:
                url = instance.photo.url  # fallback
            # force HTTPS
            parts = list(urlparse(url))
            parts[0] = "https"
            rep["photo"] = urlunparse(parts)
        else:
            rep["photo"] = None

        return rep

    def get_photo_name(self, obj):   # 👈 new method
        if obj.photo:
            return obj.photo.name.split("/")[-1]   # e.g. "Image.jpg"
        return None

class FacilityBookingSerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    facility_photo = serializers.SerializerMethodField() 
    booked_by_name = serializers.CharField(source="booked_by.full_name", read_only=True)
    photo_name =serializers.SerializerMethodField()
    class Meta:
        model = FacilityBooking
        fields = [
            "id", "facility", "facility_name", "booked_by", "booked_by_name",
            "date", "start_time", "end_time", "is_full_day", "created_at","facility_photo","photo_name",
        ]
        read_only_fields = ["booked_by"]

    def get_facility_photo(self, obj):
        request = self.context.get("request")
        if obj.facility.photo and request:
            url = request.build_absolute_uri(obj.facility.photo.url)
            parts = list(urlparse(url))
            parts[0] = "https"   # force HTTPS
            return urlunparse(parts)
        return None
    
    def get_photo_name(self, obj):   # 👈 new method
        if obj.facility.photo:
            return obj.facility.photo.name.split("/")[-1]   # e.g. "Image.jpg"
        return None