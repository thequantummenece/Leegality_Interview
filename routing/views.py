"""API views for nodes and edges."""

from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Node, Edge, RouteQuery
from .serializers import NodeSerializer, EdgeSerializer, RouteRequestSerializer
from .graph import shortest_path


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

class ShortestRouteView(APIView):
    """POST /routes/shortest finds the lowest-latency path and logs it to history."""

    def post(self, request):
        """Return 200 with the path, 400 for missing or unknown nodes, 404 if no path exists."""
        serializer = RouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        source = serializer.validated_data["source"]
        destination = serializer.validated_data["destination"]

        # Both nodes must exist; the spec treats an unknown node as a bad request.
        existing = set(Node.objects.filter(name__in=[source, destination]).values_list("name", flat=True))
        for name in (source, destination):
            if name not in existing:
                return error(f"Node '{name}' does not exist")

        # Load the whole graph as (start, end, latency) tuples in one query.
        edges = Edge.objects.values_list("source__name", "destination__name", "latency")
        result = shortest_path(edges, source, destination)
        if result is None:
            return error(f"No path exists between {source} and {destination}", status.HTTP_404_NOT_FOUND)

        total, path = result
        # Float addition can give 23.400000000000002; round for a clean response.
        total = round(total, 6)
        RouteQuery.objects.create(source=source, destination=destination, total_latency=total, path=path)
        return Response({"total_latency": total, "path": path})