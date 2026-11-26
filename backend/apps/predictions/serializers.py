from rest_framework import serializers


class NextStationDelayInputSerializer(serializers.Serializer):
    train_category = serializers.CharField(max_length=32, allow_blank=True, default="UNKNOWN")
    current_departure_delay_min = serializers.FloatField(min_value=-720, max_value=720)
    scheduled_segment_minutes = serializers.FloatField(min_value=1, max_value=1440)
    next_scheduled_hour = serializers.IntegerField(min_value=0, max_value=23)
    day_of_week = serializers.IntegerField(min_value=0, max_value=6)

    def validate_train_category(self, value):
        return value.strip() or "UNKNOWN"
