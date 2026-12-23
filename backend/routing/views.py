from rest_framework.decorators import api_view
from rest_framework.response import Response

from .planner import plan_trip
from .serializers import TripSerializer
from .services import places
from .services.http import ServiceError


def _first_message(errors) -> str:
    while isinstance(errors, (dict, list)):
        errors = next(iter(errors.values() if isinstance(errors, dict) else errors))
    return str(errors)


@api_view(["GET"])
def search_places(request):
    query = request.query_params.get("q", "").strip()[:100]
    if len(query) < 3:
        return Response([])
    try:
        return Response(places.search(query))
    except ServiceError as error:
        return Response({"message": str(error)}, status=502)


@api_view(["POST"])
def plan(request):
    trip = TripSerializer(data=request.data)
    if not trip.is_valid():
        return Response({"message": _first_message(trip.errors), "fields": trip.errors}, status=400)
    data = trip.validated_data
    try:
        return Response(plan_trip(
            (data["origin"]["lat"], data["origin"]["lon"]), (data["destination"]["lat"], data["destination"]["lon"]),
            data["departure"], data["load_lb"], int(data["interval_miles"]),
        ))
    except ServiceError as error:
        return Response({"message": str(error)}, status=502)
