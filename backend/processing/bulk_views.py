import io, json, os, zipfile, stat, re
from django.conf import settings
from django.core.files.base import ContentFile
from django.http import HttpResponse
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle
from .bulk_models import BulkBatch, BulkFile
from .bulk_serializers import BulkBatchSerializer
from .bulk_tasks import run_bulk_file, run_bulk_humanize, refresh_batch

class BulkSubmitThrottle(ScopedRateThrottle):
    scope = "bulk_submit"

class BulkRetryThrottle(ScopedRateThrottle):
    scope = "bulk_retry"

class BulkReadThrottle(ScopedRateThrottle):
    scope = "bulk_read"

ALLOWED = {'.txt','.docx','.pdf','.rtf','.md'}
MAX_FILES=100; MAX_FILE=25*1024*1024; MAX_TOTAL=200*1024*1024


def validate_file_signature(filename, data):
    ext = os.path.splitext(filename)[1].lower()
    if ext == '.pdf' and not data.startswith(b'%PDF-'):
        raise ValueError(f'{filename}: file content does not match the PDF extension.')
    if ext == '.rtf' and not data.lstrip().startswith(b'{\\rtf'):
        raise ValueError(f'{filename}: file content does not match the RTF extension.')
    if ext == '.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
                if '[Content_Types].xml' not in names or 'word/document.xml' not in names:
                    raise ValueError(f'{filename}: invalid DOCX document structure.')
                infos = archive.infolist()
                if len(infos) > 5000 or sum(info.file_size for info in infos) > 100 * 1024 * 1024:
                    raise ValueError(f'{filename}: DOCX archive expands beyond the permitted safety limits.')
                for info in infos:
                    if info.file_size and (info.compress_size == 0 or info.file_size / info.compress_size > 100):
                        raise ValueError(f'{filename}: DOCX contains a suspicious compression ratio.')
        except zipfile.BadZipFile as exc:
            raise ValueError(f'{filename}: invalid DOCX archive.') from exc
    if ext in ('.txt', '.md'):
        try: data.decode('utf-8-sig')
        except UnicodeDecodeError as exc: raise ValueError(f'{filename}: text file must use UTF-8 encoding.') from exc

def extracted_word_count(filename, data):
    validate_file_signature(filename, data)
    ext = os.path.splitext(filename)[1].lower()
    stream = io.BytesIO(data)
    if ext in ('.txt', '.md'):
        text = data.decode('utf-8-sig')
    elif ext == '.docx':
        from docx import Document as DocxDocument
        doc = DocxDocument(stream)
        text = '\n\n'.join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            text += '\n' + '\n'.join(' | '.join(cell.text for cell in row.cells) for row in table.rows)
    elif ext == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(stream)
        if len(reader.pages) > 100: raise ValueError(f'{filename}: PDF exceeds the 100-page limit.')
        text = '\n\n'.join(page.extract_text() or '' for page in reader.pages)
        if not text.strip(): raise ValueError(f'{filename}: no selectable text found; scanned PDF OCR is not enabled.')
    elif ext == '.rtf':
        from striprtf.striprtf import rtf_to_text
        text = rtf_to_text(data.decode('utf-8', errors='replace'))
    else:
        raise ValueError(f'{filename}: unsupported file type.')
    if not text.strip(): raise ValueError(f'{filename}: no readable text was found.')
    if len(text) > 200000: raise ValueError(f'{filename}: extracted text exceeds the 200,000-character limit.')
    return len(re.findall(r'\S+', text))

def clean_path(value):
    raw = str(value or '').replace('\\', '/')
    if raw.startswith('/') or re.match(r'^[A-Za-z]:', raw):
        raise ValueError('Absolute file paths are not permitted.')
    if any(ord(char) < 32 for char in raw):
        raise ValueError('File paths cannot contain control characters.')
    parts = [p for p in raw.split('/') if p not in ('', '.')]
    if not parts or any(p == '..' for p in parts):
        raise ValueError('File paths containing parent-directory traversal are not permitted.')
    cleaned = '/'.join(parts)
    if len(cleaned) > 1024:
        raise ValueError('File path exceeds the permitted length.')
    return cleaned

def collect_uploads(request):
    entries=[]; total=0; seen=set()
    raw_paths=request.data.get('relative_paths')
    uploads=request.FILES.getlist('files')
    if raw_paths:
        try:
            paths=json.loads(raw_paths)
        except (TypeError, ValueError) as exc:
            raise ValueError('Folder upload paths are invalid. Please select the files again.') from exc
        if not isinstance(paths, list) or len(paths) != len(uploads) or any(not isinstance(path, str) for path in paths):
            raise ValueError('Folder upload paths do not match the selected files. Please select the files again.')
    else:
        paths=[]
    for index, uploaded in enumerate(uploads):
        path=clean_path(paths[index] if index < len(paths) else uploaded.name)
        ext=os.path.splitext(path)[1].lower()
        if ext == '.zip':
            if uploaded.size > MAX_FILE: raise ValueError(f'{path}: ZIP exceeds 25 MB.')
            try:
                with zipfile.ZipFile(uploaded) as archive:
                    for info in archive.infolist():
                        if info.is_dir(): continue
                        if info.flag_bits & 0x1: raise ValueError('Encrypted ZIP entries are not supported.')
                        mode=(info.external_attr >> 16) & 0xFFFF
                        if stat.S_ISLNK(mode): raise ValueError('ZIP symbolic links are not permitted.')
                        inner=clean_path(info.filename)
                        if os.path.splitext(inner)[1].lower() not in ALLOWED: continue
                        if info.file_size > MAX_FILE: raise ValueError(f'{inner}: file exceeds 25 MB.')
                        if info.file_size and (info.compress_size == 0 or info.file_size / info.compress_size > 100): raise ValueError(f'{inner}: suspicious ZIP compression ratio.')
                        if inner.casefold() in seen: raise ValueError(f'{inner}: duplicate file path in batch.')
                        seen.add(inner.casefold())
                        if total + info.file_size > MAX_TOTAL: raise ValueError('ZIP contents exceed the 200 MB total batch limit.')
                        if len(entries) >= MAX_FILES: raise ValueError(f'Batch exceeds the {MAX_FILES}-file limit.')
                        data=archive.read(info)
                        if len(data) != info.file_size: raise ValueError(f'{inner}: invalid ZIP entry.')
                        entries.append((inner, data)); total += len(data)
            except zipfile.BadZipFile: raise ValueError(f'{path}: invalid ZIP archive.')
        else:
            if ext not in ALLOWED: raise ValueError(f'{path}: unsupported file type.')
            if path.casefold() in seen: raise ValueError(f'{path}: duplicate file path in batch.')
            seen.add(path.casefold())
            if uploaded.size > MAX_FILE: raise ValueError(f'{path}: file exceeds 25 MB.')
            if total + uploaded.size > MAX_TOTAL: raise ValueError('Batch exceeds the 200 MB total limit.')
            data=uploaded.read(); entries.append((path,data)); total += len(data)
    if not entries: raise ValueError('No supported files found. Upload TXT, DOCX, PDF, RTF or MD files, or a ZIP containing them.')
    if len(entries)>MAX_FILES: raise ValueError(f'Batch exceeds the {MAX_FILES}-file limit.')
    total=sum(len(data) for _,data in entries)
    if total>MAX_TOTAL: raise ValueError('Batch exceeds the 200 MB total limit.')
    return entries

@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([BulkSubmitThrottle])
def create_bulk_batch(request):
    action=request.data.get('action','detect')
    if action not in ('detect','humanize','both'): return Response({'detail':'Action must be detect, humanize or both.'},status=400)
    if request.user.plan not in {'pro', 'plus'}: return Response({'detail':'Bulk processing requires a paid plan.'},status=403)
    try:
        entries=collect_uploads(request)
        total_words=sum(extracted_word_count(path, data) for path, data in entries)
        bulk_limit = settings.CLARA_PLUS_BULK_WORD_LIMIT if request.user.plan == 'plus' else 5000
        if bulk_limit <= 0 or (request.user.plan == 'plus' and bulk_limit <= 5000):
            return Response({'detail':'Bulk processing is not configured for this plan.'},status=503)
        if total_words > bulk_limit:
            return Response({'detail':f'This {request.user.plan.title()} bulk batch allows up to {bulk_limit:,} combined extracted words. Your files contain {total_words:,} words. Nothing was queued.'},status=400)
    except (ValueError, OSError) as exc: return Response({'detail':str(exc)},status=400)
    with transaction.atomic():
        batch=BulkBatch.objects.create(owner=request.user,action=action,total_files=len(entries),status='queued')
        created=[]
        for path,data in entries:
            name=os.path.basename(path)
            item=BulkFile(batch=batch,original_name=name,relative_path=path,operation=action)
            item.file.save(name,ContentFile(data),save=False)
            item.save(); created.append(item)
    queued=0
    for item in created:
        try: run_bulk_file.delay(str(item.id)); queued+=1
        except Exception:
            item.status='failed'; item.error_message='Processing queue unavailable. Start the Celery worker and retry.'; item.save(update_fields=['status','error_message'])
    if queued == 0:
        batch.status='failed'; batch.failed_files=len(created); batch.save(update_fields=['status','failed_files'])
        return Response({'detail':'Processing queue unavailable. No files were queued.'},status=503)
    refresh_batch(batch.id)
    batch.refresh_from_db()
    return Response(BulkBatchSerializer(batch).data,status=202)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([BulkRetryThrottle])
def retry_bulk_file(request, batch_id, file_id):
    if request.user.plan not in {'pro', 'plus'}:
        return Response({'detail': 'Bulk retries require an active paid plan.'}, status=403)
    if request.user.plan == 'plus' and settings.CLARA_PLUS_BULK_WORD_LIMIT <= 5000:
        return Response({'detail': 'Plus bulk entitlements are not configured.'}, status=503)
    with transaction.atomic():
        batch = BulkBatch.objects.select_for_update().filter(pk=batch_id, owner=request.user).first()
        if batch is None:
            return Response({'detail': 'Bulk batch not found.'}, status=404)
        item = batch.files.select_for_update().filter(pk=file_id).first()
        if item is None:
            return Response({'detail': 'File not found in this batch.'}, status=404)
        if item.status != 'failed':
            return Response({'detail': 'Only failed files can be retried.'}, status=409)
        retry_word_limit = settings.CLARA_PLUS_BULK_WORD_LIMIT if request.user.plan == 'plus' else 5000
        if retry_word_limit <= 0 or (request.user.plan == 'plus' and retry_word_limit <= 5000):
            return Response({'detail': 'Bulk processing is not configured for this plan.'}, status=503)
        try:
            if item.document_id:
                source_text = item.document.original_text or item.document.current_text or ''
                retry_words = len(source_text.split())
            elif item.file:
                item.file.open('rb')
                try:
                    retry_words = extracted_word_count(item.original_name, item.file.read())
                finally:
                    item.file.close()
            else:
                retry_words = 0
        except (ValueError, OSError):
            return Response({'detail': 'The original file could not be validated for this plan limit. Upload it again as a new batch.'}, status=400)
        if retry_words > retry_word_limit:
            return Response({'detail': f'This {request.user.plan.title()} bulk retry allows up to {retry_word_limit:,} words for the file. Nothing was queued.'}, status=400)
        if item.retry_count >= 3:
            return Response({'detail': 'This file has reached the maximum of 3 retry attempts. Review the failure explanation or upload the corrected file as a new batch.'}, status=429)
        item.status = 'queued'
        item.retry_count += 1
        item.error_message = None
        item.completed_at = None
        item.result_text = None
        item.result_metadata = None
        item.save(update_fields=['status', 'retry_count', 'error_message', 'completed_at', 'result_text', 'result_metadata'])
    try:
        if item.operation == 'humanize' and item.document_id:
            run_bulk_humanize.delay(str(item.id))
        else:
            run_bulk_file.delay(str(item.id))
    except Exception:
        item.status = 'failed'
        item.error_message = 'Processing queue unavailable. Start the worker and retry later.'
        item.save(update_fields=['status', 'error_message'])
        refresh_batch(batch.id)
        return Response({'detail': item.error_message}, status=503)
    refresh_batch(batch.id)
    batch.refresh_from_db()
    return Response(BulkBatchSerializer(batch).data, status=202)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
@throttle_classes([BulkReadThrottle])
def get_bulk_batch(request,batch_id):
    batch=BulkBatch.objects.filter(pk=batch_id,owner=request.user).first()
    if not batch: return Response({'detail':'Bulk batch not found.'},status=404)
    return Response(BulkBatchSerializer(batch).data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([BulkRetryThrottle])
def humanize_bulk_files(request,batch_id):
    if request.user.plan not in {'pro', 'plus'}:
        return Response({'detail':'Bulk processing requires an active paid plan.'},status=403)
    bulk_limit = settings.CLARA_PLUS_BULK_WORD_LIMIT if request.user.plan == 'plus' else 5000
    if bulk_limit <= 0 or (request.user.plan == 'plus' and bulk_limit <= 5000):
        return Response({'detail':'Bulk processing is not configured for this plan.'},status=503)
    batch=BulkBatch.objects.filter(pk=batch_id,owner=request.user).first()
    if not batch: return Response({'detail':'Bulk batch not found.'},status=404)
    ids=request.data.get('file_ids')
    if not isinstance(ids,list) or not ids: return Response({'detail':'Select at least one file to humanize.'},status=400)
    if len(ids) > MAX_FILES or any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
        return Response({'detail':'The selected file list is invalid or contains duplicates.'},status=400)
    items=list(batch.files.filter(id__in=ids,status='completed',document__isnull=False))
    if len(items)!=len(ids): return Response({'detail':'One or more selected files are unavailable or not ready.'},status=400)
    selected_words = sum(len((item.document.original_text or item.document.current_text or '').split()) for item in items)
    if selected_words > bulk_limit:
        return Response({'detail':f'This {request.user.plan.title()} bulk operation allows up to {bulk_limit:,} combined words.'},status=400)
    for item in items:
        item.status='queued'; item.operation='humanize'; item.error_message=None; item.completed_at=None; item.result_text=None; item.save(update_fields=['status','operation','error_message','completed_at','result_text'])
        try: run_bulk_humanize.delay(str(item.id))
        except Exception:
            item.status='failed'; item.error_message='Processing queue unavailable.'; item.save(update_fields=['status','error_message'])
    refresh_batch(batch.id)
    batch.refresh_from_db()
    return Response(BulkBatchSerializer(batch).data,status=202)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
@throttle_classes([BulkReadThrottle])
def download_bulk_results(request,batch_id):
    batch=BulkBatch.objects.filter(pk=batch_id,owner=request.user).first()
    if not batch: return Response({'detail':'Bulk batch not found.'},status=404)
    output=io.BytesIO(); count=0
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for item in batch.files.filter(status__in=['completed', 'failed']):
            safe=clean_path(item.relative_path)
            base=os.path.splitext(safe)[0]
            metadata = item.result_metadata or {}
            if metadata.get('detection') is not None or item.operation in ('detect', 'both'):
                archive.writestr(base+'_report.json', json.dumps(metadata.get('detection') or {'status': item.status, 'error_message': item.error_message, 'stage_errors': metadata.get('stage_errors', {})}, indent=2))
                count += 1
            if item.result_text and (metadata.get('humanization') is not None or item.operation in ('humanize', 'both')):
                archive.writestr(base+'_humanized.txt', item.result_text)
                count += 1
            if item.status == 'failed' and item.error_message:
                archive.writestr(base+'_failure.txt', item.error_message)
                count += 1
            review = (metadata.get('humanization') or {}).get('preservation_review')
            if review is not None:
                archive.writestr(base+'_quality_review.json', json.dumps(review, indent=2))
                count += 1
        if not count: return Response({'detail':'No downloadable text results are available yet.'},status=409)
    response=HttpResponse(output.getvalue(),content_type='application/zip')
    response['Content-Disposition']=f'attachment; filename="clara-batch-{batch.id}.zip"'
    return response
