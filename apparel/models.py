from django.db import models
from user.models import User,TimeStampedUUIDModel
SIZE_CHOICES = [
        ("S", "Small"),
        ("M", "Medium"),
        ("L", "Large"),
        ("XL", "Extra Large"),
        ("XXL", "2XL"),
        ("XXXL", "3XL"),
    ]
class Apparel(TimeStampedUUIDModel):
    
    name = models.CharField(max_length=255, unique=True)
    photo = models.ImageField(upload_to="apparels/", null=True, blank=True)

    @property
    def total_quantity(self):
        return sum(size.quantity for size in self.sizes.all())

    def sizes_info(self):
        return [
            {
                "size": size.get_size_display(),
                "size_code": size.size,
                "quantity": size.quantity
            }
            for size in self.sizes.all().order_by("size")
        ]

class ApparelSize(TimeStampedUUIDModel):
    SIZE_CHOICES = [
        ("S", "Small"),
        ("M", "Medium"),
        ("L", "Large"),
        ("XL", "Extra Large"),
        ("XXL", "2XL"),
        ("XXXL", "3XL"),
    ]
    apparel = models.ForeignKey(Apparel, related_name="sizes", on_delete=models.CASCADE)
    size = models.CharField(max_length=5, choices=SIZE_CHOICES)
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("apparel", "size")


class ApparelRequest(TimeStampedUUIDModel):
    STATUS_CHOICES = [
        ('requested', 'Requested'),
        ('delivered', 'Delivered'),
        ('store', 'In Store'),
    ]
    apparel = models.ForeignKey(Apparel, on_delete=models.CASCADE)
    player_staff = models.ForeignKey(User, on_delete=models.CASCADE)
    request_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="apparel_requests_as_requester"
    )
    quantity = models.PositiveIntegerField()
    size = models.CharField(max_length=5, choices=SIZE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='requested')
    date_of_delivery = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.apparel.name} to {self.player_staff.get_full_name()} - {self.status}"