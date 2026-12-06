from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.conf import settings
from .model_gateway import model_configuration,generation_health,detector_health
@api_view(["GET"])
@permission_classes([AllowAny])
def model_status(request):
    configured=bool(settings.CLAUDE_API_KEY and settings.CLAUDE_MODEL)
    state={"status":"configured","provider":"anthropic","model":settings.CLAUDE_MODEL} if configured else {"status":"not_configured"}
    return Response({"configuration":model_configuration(),"services":{"generation":state,"detector":state},"note":"Reachability does not prove model quality or production readiness."})
