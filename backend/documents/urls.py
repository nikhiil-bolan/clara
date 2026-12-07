from django.urls import path
from . import views
urlpatterns=[path("",views.document_collection),path("<uuid:document_id>",views.document_detail),path("<uuid:document_id>/versions",views.document_versions),path("<uuid:document_id>/versions/<int:version_number>",views.document_version_detail),path("<uuid:document_id>/versions/<int:version_number>/restore",views.restore_document_version)]
