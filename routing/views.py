from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Node
from .serializers import NodeSerializer


def error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message}, status=code)


def first_error(errors):
    field, messages = next(iter(errors.items()))
    return f"{field}: {messages[0]}"


class NodeListCreateView(APIView):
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