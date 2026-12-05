from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .history_views import ChangeRecordViewSet

router = DefaultRouter()
router.register("change-history", ChangeRecordViewSet, basename="change-history")

urlpatterns = [path("", include(router.urls))]
