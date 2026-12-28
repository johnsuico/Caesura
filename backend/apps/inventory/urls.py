from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("equipment-items", views.EquipmentItemViewSet, basename="equipment-item")
router.register("checkouts", views.CheckoutViewSet, basename="checkout")
router.register("repair-tickets", views.RepairTicketViewSet, basename="repair-ticket")

urlpatterns = [path("", include(router.urls))]
