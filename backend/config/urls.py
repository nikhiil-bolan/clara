from django.urls import path, include
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.conf import settings

@api_view(["GET"])
@permission_classes([AllowAny])
def root(request):
    return Response({"name":"CLARA API","status":"running","version":"0.7.0-django"})
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status":"ok","service":"clara-api"})
urlpatterns = [path("", root), path("health", health), path("api/v1/auth/", include("accounts.urls")), path("api/v1/documents/", include("documents.urls")), path("api/v1/processing/jobs/", include("processing.urls")), path("api/v1/bulk/", include("processing.bulk_urls")), path("api/v1/models/", include("services.urls")), path("api/v1/system/", include("services.system_urls"))]
