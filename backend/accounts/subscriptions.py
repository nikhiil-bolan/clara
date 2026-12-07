from django.db import transaction
from .models import Subscription

ENTITLED_STATUSES = {"active", "trialing"}

@transaction.atomic
def sync_subscription_entitlement(subscription: Subscription) -> None:
    """Apply plan access from a subscription already verified by a billing provider."""
    locked = Subscription.objects.select_for_update().select_related("user").get(pk=subscription.pk)
    user = locked.user
    active = Subscription.objects.filter(user=user, status__in=ENTITLED_STATUSES).order_by("-created_at").first()
    target_plan = active.plan if active else "free"
    if user.plan != target_plan:
        user.plan = target_plan
        user.save(update_fields=["plan", "updated_at"])
