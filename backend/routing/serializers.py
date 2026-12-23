from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

MAX_DAYS_AHEAD = 10  # the forecast covers 16 days, and a long trip needs room after departure


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class TripSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=200_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure(self, value):
        now = timezone.now()
        if value < now - timedelta(hours=1):
            raise serializers.ValidationError("Choose a departure time that has not passed.")
        if value > now + timedelta(days=MAX_DAYS_AHEAD):
            raise serializers.ValidationError(f"Forecasts are only reliable for the next {MAX_DAYS_AHEAD} days.")
        return value

    def validate(self, trip):
        a, b = trip["origin"], trip["destination"]
        if abs(a["lat"] - b["lat"]) < 0.01 and abs(a["lon"] - b["lon"]) < 0.01:
            raise serializers.ValidationError("Origin and destination are the same place.")
        return trip
