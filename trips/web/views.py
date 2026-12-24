"""The map page. It shows the same answer as the API, drawn for a person."""

from django.shortcuts import render
from django.views import View

from trips.api.errors import status_code_for
from trips.api.serializers import TripSerializer
from trips.dependencies import get_trip_planner
from trips.domain.errors import TripError


class TripMapView(View):
    def get(self, request):
        start = request.GET.get("start", "").strip()
        finish = request.GET.get("finish", "").strip()
        context = {"start": start, "finish": finish}
        status = 200

        if start and finish:
            try:
                trip = get_trip_planner().plan(start, finish)
                context["trip"] = TripSerializer(trip).data
            except TripError as exc:
                context["error"] = str(exc)
                status = status_code_for(exc)
        elif start or finish:
            context["error"] = "Enter both a start and a finish."
            status = 400

        return render(request, "trips/map.html", context, status=status)
