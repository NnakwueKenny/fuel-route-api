from django.urls import path

from trips.views import TripMapView, TripView


urlpatterns = [
    path("api/route/", TripView.as_view(), name="trip"),
    path("", TripMapView.as_view(), name="trip-map"),
]
