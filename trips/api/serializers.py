"""What the API accepts, and the shape of its answer."""

from rest_framework import serializers

from trips.domain.entities import Trip


class RoundedField(serializers.FloatField):
    def __init__(self, places: int, **kwargs) -> None:
        self.places = places
        super().__init__(**kwargs)

    def to_representation(self, value: float) -> float:
        return round(value, self.places)


class TripRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=200)
    finish = serializers.CharField(max_length=200)


class PlaceSerializer(serializers.Serializer):
    name = serializers.CharField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class FuelStopSerializer(serializers.Serializer):
    mile = RoundedField(1, source="option.mile")
    name = serializers.CharField(source="option.name")
    address = serializers.CharField(source="option.address")
    city = serializers.CharField(source="option.city")
    state = serializers.CharField(source="option.state")
    latitude = serializers.FloatField(source="option.latitude")
    longitude = serializers.FloatField(source="option.longitude")
    miles_from_road = RoundedField(1, source="option.miles_from_road")
    price_per_gallon = serializers.FloatField(source="option.price")
    gallons = serializers.FloatField()
    cost = serializers.FloatField()
    note = serializers.CharField(source="option.note")


class TripSerializer(serializers.Serializer):
    start = PlaceSerializer()
    finish = PlaceSerializer()
    distance_miles = RoundedField(1, source="miles")
    drive_hours = RoundedField(1, source="hours")
    total_gallons = RoundedField(2)
    total_fuel_cost = RoundedField(2, source="total_cost")
    fuel_stops = FuelStopSerializer(many=True, source="stops")
    route = serializers.SerializerMethodField()

    def get_route(self, trip: Trip) -> dict:
        return {"type": "LineString", "coordinates": trip.line}
