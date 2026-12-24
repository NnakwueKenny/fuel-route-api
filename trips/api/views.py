"""The JSON endpoint."""

from urllib.parse import urlencode

from django.urls import reverse
from rest_framework.response import Response
from rest_framework.views import APIView

from trips.dependencies import get_trip_planner

from .serializers import TripRequestSerializer, TripSerializer


class TripView(APIView):
    """GET /api/route/?start=Chicago, IL&finish=Dallas, TX"""

    def get(self, request):
        query = TripRequestSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        start, finish = query.validated_data["start"], query.validated_data["finish"]

        trip = get_trip_planner().plan(start, finish)

        map_page = reverse("trip-map") + "?" + urlencode({"start": start, "finish": finish})
        return Response(
            {**TripSerializer(trip).data, "map_url": request.build_absolute_uri(map_page)}
        )
