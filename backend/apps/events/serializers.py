from rest_framework import serializers

from .models import AttendanceRecord, Event


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = [
            "id",
            "school",
            "school_year",
            "ensemble",
            "title",
            "event_type",
            "starts_at",
            "ends_at",
            "call_time",
            "location",
            "requires_uniform",
            "travel_notes",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_ensemble(self, value):
        if value is not None and value.school_id != self.initial_data.get("school"):
            raise serializers.ValidationError("Ensemble belongs to a different school.")
        return value

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        call_time = attrs.get("call_time", getattr(self.instance, "call_time", None))
        if ends_at and starts_at and ends_at <= starts_at:
            raise serializers.ValidationError({"ends_at": "Must be after starts_at."})
        if call_time and starts_at and call_time > starts_at:
            raise serializers.ValidationError({"call_time": "Must not be after starts_at."})
        return attrs


class AttendanceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "event",
            "student",
            "status",
            "recorded_by",
            "note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "recorded_by", "created_at", "updated_at"]

    def validate(self, attrs):
        event = attrs.get("event", getattr(self.instance, "event", None))
        student = attrs.get("student", getattr(self.instance, "student", None))
        if event and student and student.school_id != event.school_id:
            raise serializers.ValidationError("Student belongs to a different school than event.")
        return attrs

    def create(self, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data["recorded_by"] = self.context["request"].user
        return super().update(instance, validated_data)


class AttendanceMarkItemSerializer(serializers.Serializer):
    student = serializers.IntegerField()
    status = serializers.ChoiceField(choices=AttendanceRecord.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)


class AttendanceMarkSerializer(serializers.Serializer):
    """Bulk upsert of marks for one event: POST {event, records: [...]}."""

    event = serializers.PrimaryKeyRelatedField(queryset=Event.objects.all())
    records = AttendanceMarkItemSerializer(many=True, min_length=1)
