from django.urls import path
from .views import model_status
urlpatterns=[path("status",model_status)]
