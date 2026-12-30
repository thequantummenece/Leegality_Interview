"""Request validation and response shapes for the routing API."""

import math

from rest_framework import serializers
from .models import Node, Edge, RouteQuery


class NodeSerializer(serializers.ModelSerializer):

    """Validates and returns a node.

    Missing, blank and duplicate names are rejected through the model's
    unique=True field.
    """

    class Meta:
        model = Node
        fields = ["id", "name"]

class EdgeSerializer(serializers.ModelSerializer):

    """Validates and returns a one-way edge between two existing nodes.

    Clients send node names, not ids. Duplicate edges are rejected through
    the model's unique_edge constraint.
    """

    source = serializers.SlugRelatedField(slug_field="name", queryset=Node.objects.all())
    destination = serializers.SlugRelatedField(slug_field="name", queryset=Node.objects.all())

    class Meta:
        model = Edge
        fields = ["id", "source", "destination", "latency"]

    def validate_latency(self, value):
        """Reject zero, negative, NaN and infinite latency."""
        if not math.isfinite(value) or value <= 0:
            raise serializers.ValidationError("must be a number greater than 0.")
        return value

    def validate(self, data):
        """Reject an edge from a node to itself."""
        if data["source"] == data["destination"]:
            raise serializers.ValidationError("source and destination must be different.")
        return data

class RouteRequestSerializer(serializers.Serializer):
    """Validates the body of POST /routes/shortest."""

    source = serializers.CharField(max_length=100)
    destination = serializers.CharField(max_length=100)

class RouteQuerySerializer(serializers.ModelSerializer):
    """Shape of one history record in GET /routes/history."""

    class Meta:
        model = RouteQuery
        fields = ["id", "source", "destination", "total_latency", "path", "created_at"]


class HistoryFilterSerializer(serializers.Serializer):
    """Validates the optional query parameters of GET /routes/history."""

    source = serializers.CharField(required=False)
    destination = serializers.CharField(required=False)
    limit = serializers.IntegerField(required=False, min_value=1)
    date_from = serializers.DateTimeField(required=False)
    date_to = serializers.DateTimeField(required=False)

    def validate(self, data):
        """Reject a date range that ends before it starts."""
        if "date_from" in data and "date_to" in data and data["date_from"] > data["date_to"]:
            raise serializers.ValidationError("date_from must be before date_to.")
        return data