# apparel/serializers.py
from rest_framework import serializers
from .models import Apparel, ApparelRequest, ApparelSize
from urllib.parse import urlparse, urlunparse

class ApparelSizeSerializer(serializers.ModelSerializer):
    size_display = serializers.CharField(source="get_size_display", read_only=True)

    class Meta:
        model = ApparelSize
        fields = ["id", "size", "size_display", "quantity"]

class ApparelUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False)
    size = serializers.ChoiceField(choices=ApparelSize.SIZE_CHOICES, required=False)
    quantity = serializers.IntegerField(required=False)
    photo = serializers.ImageField(required=False)

    def update(self, instance, validated_data):
        # Update name/photo if provided
        instance.name = validated_data.get("name", instance.name)
        photo = validated_data.get("photo")
        if photo:
            instance.photo = photo
        instance.save()

        size = validated_data.get("size")
        qty = validated_data.get("quantity")

        if size and qty is not None:
            size_obj, created = ApparelSize.objects.get_or_create(
                apparel=instance, size=size, defaults={"quantity": qty}
            )
            if not created:
                size_obj.quantity = qty   # overwrite (or += qty if you want increment)
                size_obj.save()

        return instance

class ApparelSerializer(serializers.ModelSerializer):
    # total_quantity = serializers.IntegerField(source="total_quantity", read_only=True)
    sizes_info = serializers.SerializerMethodField()
    photo = serializers.SerializerMethodField()
    photo_name = serializers.SerializerMethodField()
    class Meta:
        model = Apparel
        fields = ["id", "name", "photo", "total_quantity", "sizes_info","photo_name"]

    def get_photo_name(self, obj):   # 👈 new method
        if obj.photo:
            return obj.photo.name.split("/")[-1]   # e.g. "Image.jpg"
        return None

    def get_sizes_info(self, obj):
        return obj.sizes_info()
    
    def get_photo(self, obj):
        request = self.context.get("request")


        if obj.photo and request:
            url = request.build_absolute_uri(obj.photo.url)
            # force https
            parts = list(urlparse(url))
            parts[0] = "https"
            return urlunparse(parts)
        return None

class ApparelCreateSerializer(serializers.Serializer):
    name = serializers.CharField()
    size = serializers.ChoiceField(choices=ApparelSize.SIZE_CHOICES)
    quantity = serializers.IntegerField()
    photo = serializers.ImageField(required=False)

    def create(self, validated_data):
        name = validated_data["name"]
        size = validated_data["size"]
        qty = validated_data["quantity"]
        photo = validated_data.get("photo", None)
        apparel, created = Apparel.objects.get_or_create(name=name, defaults={"photo": photo})

        if not created and photo and not apparel.photo:
            apparel.photo = photo
            apparel.save()

        size_obj, size_created = ApparelSize.objects.get_or_create(
            apparel=apparel,
            size=size,
            defaults={"quantity": qty}
        )
        if not size_created:
            size_obj.quantity += qty
            size_obj.save()
        print(apparel)
        return apparel


class ApparelRequestSerializer(serializers.ModelSerializer):
    apparel_name = serializers.CharField(source="apparel.name", read_only=True)
    requested_by_name = serializers.CharField(source="request_by.full_name", read_only=True)
    delivered_to_name = serializers.CharField(source="player_staff.full_name", read_only=True)
    playerstafff_name = serializers.CharField(source="player_staff.full_name", read_only=True)
    apparel_photo = serializers.SerializerMethodField()   # 👈 new field

    class Meta:
        model = ApparelRequest
        fields = [
            "id", "apparel", "apparel_name",
            "player_staff", "quantity", "size","apparel_photo",
            "status", "date_of_delivery", "created_at","request_by","playerstafff_name", "updated_at","requested_by_name","delivered_to_name"
        ]

    def get_apparel_photo(self, obj):
        request = self.context.get("request")
        if obj.apparel.photo and request:
            url = request.build_absolute_uri(obj.apparel.photo.url)
            parts = list(urlparse(url))
            parts[0] = "https"   # force HTTPS
            return urlunparse(parts)
        return None
    def get_delivered_to_name(self, obj):
        # Only relevant when delivered
        if obj.status == "delivered" and obj.player_staff:
            return obj.player_staff.full_name
        return None
    
    def validate(self, attrs):
        # Determine the final values after PATCH/PUT
        instance = getattr(self, "instance", None)
        apparel = attrs.get("apparel") or (instance.apparel if instance else None)
        size = attrs.get("size") or (instance.size if instance else None)
        status_val = attrs.get("status") or (instance.status if instance else "requested")
        qty = attrs.get("quantity") or (instance.quantity if instance else None)

        if not apparel or not size or not qty:
            return attrs  # let field-level validators complain if missing

        # size must exist for that apparel
        if not ApparelSize.objects.filter(apparel=apparel, size=size).exists():
            raise serializers.ValidationError(
                {"size": f"Size '{size}' not available for '{apparel.name}'"}
            )

        # If creating/editing directly to delivered, check stock up front
        if (instance is None and status_val == "delivered") or (
            instance is not None and instance.status != "delivered" and status_val == "delivered"
        ):
            variant_qty = ApparelSize.objects.get(apparel=apparel, size=size).quantity
            if variant_qty < qty:
                raise serializers.ValidationError({"quantity": "Insufficient stock for delivery."})

        return attrs