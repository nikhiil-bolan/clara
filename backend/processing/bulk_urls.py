from django.urls import path
from .bulk_views import create_bulk_batch,get_bulk_batch,humanize_bulk_files,download_bulk_results,retry_bulk_file
urlpatterns=[
 path('jobs',create_bulk_batch,name='bulk-create'),
 path('jobs/<uuid:batch_id>',get_bulk_batch,name='bulk-detail'),
 path('jobs/<uuid:batch_id>/humanize',humanize_bulk_files,name='bulk-humanize'),\n path('jobs/<uuid:batch_id>/files/<uuid:file_id>/retry',retry_bulk_file,name='bulk-file-retry'),
 path('jobs/<uuid:batch_id>/download',download_bulk_results,name='bulk-download'),
]
