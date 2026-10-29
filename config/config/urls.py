from django.contrib import admin
from django.urls import path, include

admin.site.site_header = "BBMS | Blood Bank Management"
admin.site.site_title = "BBMS Administration"
admin.site.index_title = "System Administration"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('bloodbank.urls')),
]
