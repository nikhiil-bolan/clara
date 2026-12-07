from django.db import transaction
from .models import Subscription

ENTITLED_STATUSES = {"active", "trialing"}

@transaction.atomic
def sync_subscription_entitlement(subscription: Subscription) -> None:
    """Apply plan access from a subscription already verified by a billing provider."""
    locked = Subscription.objects.select_for_update().select_related("user").get(pk=subscription.pk)
    user = locked.user
    active = locked.status in ENTITLED_STATUSES
    if user.plan != (locked.plan if active else "free"):
        user.plan = locked.plan if active else "free"
        user.save(update_fields=["plan", "updated_at"])
