import re

from rest_framework import serializers


class LiveTrackingQuerySerializer(serializers.Serializer):
    date = serializers.DateField(required=False, input_formats=("%Y-%m-%d",))


def validate_train_number(value):
    value = value.strip()
    if not 1 <= len(value) <= 20 or re.fullmatch(r"[0-9A-Za-z _/-]+", value) is None:
        raise serializers.ValidationError("Enter a valid train number.")
    return value
