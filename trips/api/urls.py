from django.urls import path

from .views import TripView


urlpatterns = [
    path("route/", TripView.as_view(), name="trip"),
]
