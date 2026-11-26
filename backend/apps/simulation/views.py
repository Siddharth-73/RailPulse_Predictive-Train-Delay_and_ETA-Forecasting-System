from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SimulationSession
from .services import apply_simulation_action, simulation_options, simulation_payload, start_simulation


class SimulationOptionsView(APIView):
    def get(self, request):
        return Response({"results": simulation_options()})


class SimulationStartView(APIView):
    def post(self, request):
        schedule_id = request.data.get("schedule_id")
        if not schedule_id:
            return Response({"detail": "Choose a train schedule."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            session = start_simulation(schedule_id=schedule_id, user=request.user)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(simulation_payload(session), status=status.HTTP_201_CREATED)


class SimulationDetailView(APIView):
    def get(self, request, session_id):
        session = get_object_or_404(
            SimulationSession.objects.select_related("schedule__train", "state"),
            pk=session_id,
        )
        return Response(simulation_payload(session))


class SimulationActionView(APIView):
    def post(self, request, session_id):
        session = get_object_or_404(
            SimulationSession.objects.select_related("schedule__train", "state"),
            pk=session_id,
        )
        action = request.data.get("action", "")
        try:
            session = apply_simulation_action(session, action, request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(simulation_payload(session))
