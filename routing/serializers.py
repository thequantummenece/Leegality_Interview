import math

from rest_framework import serializers
from .models import Node, Edge


class NodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Node
        fields = ["id", "name"]

class EdgeSerializer(serializers.ModelSerializer):
    source = serializers.SlugRelatedField(slug_field="name", queryset=Node.objects.all())
    destination = serializers.SlugRelatedField(slug_field="name", queryset=Node.objects.all())

    class Meta:
        model = Edge
        fields = ["id", "source", "destination", "latency"]

    def validate_latency(self, value):
        if not math.isfinite(value) or value <= 0:
            raise serializers.ValidationError("must be a number greater than 0.")
        return value

    def validate(self, data):
        if data["source"] == data["destination"]:
            raise serializers.ValidationError("source and destination must be different.")
        return data