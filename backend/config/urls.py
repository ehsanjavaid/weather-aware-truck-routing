from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.urls import path

from routing.views import plan, search_places


def app(request):
    """The built React app. In development Vite serves it instead."""
    page = settings.FRONTEND_DIR / "index.html"
    if not page.exists():
        return HttpResponse("Build the frontend first: npm run build", status=503)
    return FileResponse(page.open("rb"), headers={"Cache-Control": "no-cache"})


urlpatterns = [
    path("api/places", search_places),
    path("api/plan", plan),
    path("", app),
]
