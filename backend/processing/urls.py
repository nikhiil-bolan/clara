from django.urls import path
from . import views

urlpatterns = [
    path("", views.create_job),
    path("guest", views.guest_process),
    path("<uuid:job_id>", views.get_job),
]
