from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("fee-categories", views.FeeCategoryViewSet, basename="fee-category")
router.register("student-fees", views.StudentFeeViewSet, basename="student-fee")
router.register("payments", views.PaymentViewSet, basename="payment")

urlpatterns = [path("", include(router.urls))]
