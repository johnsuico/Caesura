from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import AdminUsersView, CaeTokenObtainPairView, MeView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("users/", AdminUsersView.as_view(), name="admin_users"),
    path("token/", CaeTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeView.as_view(), name="me"),
]
