"""The JSON endpoint and the map page."""

from urllib.parse import urlencode

from django.shortcuts import render
from django.urls import reverse
from django.views import View
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from .planner import plan_trip
from .serializers import TripRequestSerializer


class TripView(APIView):
    """GET /api/route/?start=Chicago, IL&finish=Dallas, TX"""

    def get(self, request):
        query = TripRequestSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        start, finish = query.validated_data["start"], query.validated_data["finish"]
        trip = plan_trip(start, finish)

        map_page = reverse("trip-map") + "?" + urlencode({"start": start, "finish": finish})
        return Response({**trip, "map_url": request.build_absolute_uri(map_page)})


class TripMapView(View):
    """The same trip drawn on a map, with a form to try another."""

    def get(self, request):
        start = request.GET.get("start", "").strip()
        finish = request.GET.get("finish", "").strip()
        context = {"start": start, "finish": finish}
        status = 200

        if start and finish:
            try:
                context["trip"] = plan_trip(start, finish)
            except APIException as exc:
                context["error"] = exc.detail
                status = exc.status_code
        elif start or finish:
            context["error"] = "Enter both a start and a finish."
            status = 400

        return render(request, "trips/map.html", context, status=status)
