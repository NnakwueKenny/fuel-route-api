from django.urls import include, path


urlpatterns = [
    path("api/", include("trips.api.urls")),
    path("", include("trips.web.urls")),
]
