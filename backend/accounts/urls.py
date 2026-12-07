from django.urls import path
from . import views
urlpatterns = [path("register", views.register), path("login", views.login), path("me", views.me), path("usage", views.usage_summary), path("plans", views.plan_catalog), path("subscription", views.subscription_summary), path("billing/checkout", views.create_billing_checkout), path("billing/portal", views.create_billing_portal), path("billing/paddle/webhook", views.paddle_webhook), path("refresh", views.refresh), path("logout", views.logout)]
