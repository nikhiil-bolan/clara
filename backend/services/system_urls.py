from django.urls import path
from .system_views import system_info,dependency_health
urlpatterns=[path("info",system_info),path("health",dependency_health)]
