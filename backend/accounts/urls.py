from django.urls import path
from . import views
urlpatterns = [path("register", views.register), path("login", views.login), path("me", views.me), path("usage", views.usage_summary), path("plans", views.plan_catalog), path("subscription", views.subscription_summary), path("refresh", views.refresh), path("logout", views.logout)]
