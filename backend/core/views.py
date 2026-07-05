"""Walking-skeleton views. Real module endpoints land per-sprint (S1+)."""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Unauthenticated liveness probe - proves URL -> DRF -> JSON wiring.

    Carries no data, so AllowAny is safe; every data endpoint stays under
    the project-wide IsAuthenticated default.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'status': 'ok', 'app': 'concord'})
