from django.contrib import admin
from . models import Apparel,ApparelRequest,ApparelSize
# Register your models here.

admin.site.register(Apparel)
admin.site.register(ApparelRequest)
admin.site.register(ApparelSize)