from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .permissions import IsDirector
from .serializers import (
    AdminCreateUserSerializer,
    CaeTokenObtainPairSerializer,
    RegisterSerializer,
    UserProfileSerializer,
)

User = get_user_model()


class RegisterView(APIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserProfileSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUsersView(APIView):
    """Director-only staff management (D32).

    POST creates a user (any role, including director) inside the caller's
    school — the school is forced from ``request.user`` and is never read from
    the request body. GET lists the users of the caller's school.
    """

    permission_classes = [IsAuthenticated, IsDirector]

    def post(self, request):
        if request.user.school_id is None:
            return Response(
                {"detail": "A director must belong to a school before creating staff accounts."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = AdminCreateUserSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserProfileSerializer(user).data, status=status.HTTP_201_CREATED)

    def get(self, request):
        if request.user.school_id is None:
            return Response([], status=status.HTTP_200_OK)
        users = User.objects.filter(school_id=request.user.school_id).order_by(
            "role", "last_name", "first_name", "username"
        )
        return Response(
            UserProfileSerializer(users, many=True).data, status=status.HTTP_200_OK
        )


class CaeTokenObtainPairView(TokenObtainPairView):
    serializer_class = CaeTokenObtainPairSerializer


class MeView(APIView):
    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)

    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
