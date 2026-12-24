from django.urls import path

from .views import TripMapView


urlpatterns = [
    path("", TripMapView.as_view(), name="trip-map"),
]
