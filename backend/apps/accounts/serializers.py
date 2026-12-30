from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)
    role = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "school",
            "is_active",
            "date_joined",
        ]
        read_only_fields = ["id", "school", "is_active", "date_joined"]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_role(self, obj):
        return obj.get_role_display()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, min_length=8, style={"input_type": "password"}
    )
    role = serializers.ChoiceField(choices=User.Role.values)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
            "role",
            "school",
        ]

    def validate_role(self, value):
        # Director accounts cannot be created via public registration (D31);
        # they are created only by seed_demo or an administrator.
        if value == User.Role.DIRECTOR:
            raise serializers.ValidationError(
                "Director accounts cannot be created via public registration."
            )
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class AdminCreateUserSerializer(serializers.ModelSerializer):
    """Admin-only user creation (D32): the director role IS allowed here.

    Deliberately a separate serializer from ``RegisterSerializer`` so the D31
    public-registration director block stays untouched. There is no ``school``
    input field on purpose: the school is forced server-side from the calling
    director (``create()`` reads it off ``context["request"].user``), and any
    ``school`` key in the request body is ignored.
    """

    password = serializers.CharField(
        write_only=True, min_length=8, style={"input_type": "password"}
    )
    role = serializers.ChoiceField(choices=User.Role.values)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
            "role",
        ]

    def create(self, validated_data):
        return User.objects.create_user(
            **validated_data,
            school=self.context["request"].user.school,
        )


class CaeTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Standard JWT pair, with identity claims embedded in the token itself.

    The claims are also echoed in the response body (``role``,
    ``school_id``, ``full_name``) so SPA clients don't have to decode the
    JWT to know who signed in — see ``frontend/src/app/core/api.service.ts``
    ``TokenResponse``.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["school_id"] = user.school_id
        token["full_name"] = user.get_full_name()
        return token

    def validate(self, attrs):
        # Echo the identity claims in the response body as well. The base
        # TokenViewBase.post returns serializer.validated_data (not
        # .data), so this is the only hook that shapes the response.
        data = super().validate(attrs)
        data["role"] = self.user.role
        data["school_id"] = self.user.school_id
        data["full_name"] = self.user.get_full_name()
        return data
