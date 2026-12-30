"""API views for nodes and edges."""

from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Node, Edge
from .serializers import NodeSerializer, EdgeSerializer


def error(message, code=status.HTTP_400_BAD_REQUEST):
    """Return an error in the API's single format: {"error": "..."}."""
    return Response({"error": message}, status=code)


def first_error(errors):
    """Turn DRF's {field: [messages]} errors into one readable line."""
    field, messages = next(iter(errors.items()))
    return f"{field}: {messages[0]}"


class NodeListCreateView(APIView):
    """GET /nodes lists all nodes. POST /nodes creates one."""
    
    def get(self, request):
        nodes = Node.objects.order_by("id")
        return Response(NodeSerializer(nodes, many=True).data)

    def post(self, request):
        serializer = NodeSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        try:
            serializer.save()
        except IntegrityError:
            return error("name: node with this name already exists")
        return Response(serializer.data, status=status.HTTP_201_CREATED)

class EdgeListCreateView(APIView):
    """GET /edges lists all edges. POST /edges creates one."""
    def get(self, request):
        edges = Edge.objects.select_related("source", "destination").order_by("id")
        return Response(EdgeSerializer(edges, many=True).data)

    def post(self, request):
        serializer = EdgeSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        try:
            serializer.save()
        except IntegrityError:
            return error("edge between these nodes already exists.")
        return Response(serializer.data, status=status.HTTP_201_CREATED)