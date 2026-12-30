from django.db import models
from django.db.models import F, Q


class Node(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Edge(models.Model):
    source = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="outgoing_edges")
    destination = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="incoming_edges")
    latency = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "destination"], name="unique_edge"),
            models.CheckConstraint(condition=Q(latency__gt=0), name="latency_positive"),
            models.CheckConstraint(condition=~Q(source=F("destination")), name="no_self_loop"),
        ]

    def __str__(self):
        return f"{self.source} -> {self.destination} ({self.latency})"


class RouteQuery(models.Model):
    source = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    total_latency = models.FloatField()
    path = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]