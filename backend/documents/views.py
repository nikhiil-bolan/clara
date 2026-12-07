from django.db import transaction
from django.db.models import Q, Max
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle
from .models import Document, DocumentVersion
from .serializers import DocumentCreateSerializer, DocumentUpdateSerializer, DocumentSerializer, DocumentVersionSerializer

class DocumentReadThrottle(ScopedRateThrottle):
    scope = "document_read"

class DocumentWriteThrottle(ScopedRateThrottle):
    scope = "document_write"

class DocumentHistoryThrottle(ScopedRateThrottle):
    scope = "document_history"

def owned_document(user, document_id): return get_object_or_404(Document, id=document_id, owner=user)
def snapshot(document):
    latest = document.versions.aggregate(value=Max("version_number"))["value"] or 0
    content = document.current_text or ""
    DocumentVersion.objects.create(document=document, version_number=latest+1, title=document.title, content=content, character_count=len(content))
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([DocumentWriteThrottle])
def document_collection(request):
    if request.method == "GET":
        q=request.query_params.get("q")
        try:
            limit=min(max(int(request.query_params.get("limit",20)),1),100)
            offset=max(int(request.query_params.get("offset",0)),0)
        except (TypeError, ValueError):
            return Response({"detail":"Limit and offset must be valid whole numbers."}, status=400)
        qs=Document.objects.filter(owner=request.user)
        if q and q.strip(): qs=qs.filter(Q(title__icontains=q.strip())|Q(current_text__icontains=q.strip()))
        total=qs.count(); items=qs.order_by("-updated_at","id")[offset:offset+limit]
        return Response({"items":DocumentSerializer(items,many=True).data,"total":total,"limit":limit,"offset":offset})
    s=DocumentCreateSerializer(data=request.data); s.is_valid(raise_exception=True); d=s.validated_data; content=d["content"]
    with transaction.atomic():
        doc=Document.objects.create(owner=request.user,title=d["title"],original_text=content,current_text=content,character_count=len(content)); snapshot(doc)
    return Response(DocumentSerializer(doc).data,status=201)
@api_view(["GET","PATCH","DELETE"])
@permission_classes([IsAuthenticated])
@throttle_classes([DocumentWriteThrottle])
def document_detail(request, document_id):
    if request.method=="GET": return Response(DocumentSerializer(owned_document(request.user,document_id)).data)
    if request.method=="DELETE":
        owned_document(request.user,document_id).delete(); return Response(status=204)
    s=DocumentUpdateSerializer(data=request.data); s.is_valid(raise_exception=True); changes=s.validated_data
    if not changes: return Response({"detail":"Provide a title or content to update"},status=400)
    with transaction.atomic():
        doc=Document.objects.select_for_update().filter(id=document_id,owner=request.user).first()
        if doc is None: return Response({"detail":"Document not found"},status=404)
        if "title" in changes: doc.title=changes["title"]
        if "content" in changes:
            doc.current_text=changes["content"]; doc.character_count=len(changes["content"] or "")
        doc.save(); snapshot(doc)
    return Response(DocumentSerializer(doc).data)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@throttle_classes([DocumentHistoryThrottle])
def document_versions(request, document_id):
    doc=owned_document(request.user,document_id)
    return Response(DocumentVersionSerializer(doc.versions.order_by("-version_number"),many=True).data)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
@throttle_classes([DocumentHistoryThrottle])
def document_version_detail(request, document_id, version_number):
    doc=owned_document(request.user,document_id); version=get_object_or_404(DocumentVersion,document=doc,version_number=version_number)
    return Response(DocumentVersionSerializer(version).data)

@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([DocumentWriteThrottle])
def restore_document_version(request, document_id, version_number):
    with transaction.atomic():
        doc = Document.objects.select_for_update().filter(id=document_id, owner=request.user).first()
        if doc is None:
            return Response({"detail": "Document not found"}, status=404)
        version = get_object_or_404(DocumentVersion, document=doc, version_number=version_number)
        if doc.title == version.title and (doc.current_text or "") == version.content:
            return Response({"detail": "This version is already the current document."}, status=409)
        # Preserve the current working copy before replacing it with the selected snapshot.
        snapshot(doc)
        doc.title = version.title
        doc.current_text = version.content
        doc.character_count = len(version.content)
        doc.save(update_fields=["title", "current_text", "character_count", "updated_at"])
    return Response(DocumentSerializer(doc).data)
