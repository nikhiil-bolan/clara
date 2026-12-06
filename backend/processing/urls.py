from django.urls import path
from . import views
urlpatterns=[path("",views.create_job),path("<uuid:job_id>",views.get_job)]
