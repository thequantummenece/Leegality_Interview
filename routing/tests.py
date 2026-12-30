from rest_framework import status
from rest_framework.test import APITestCase

from .models import Node


class NodeTests(APITestCase):
    def test_create_node(self):
        response = self.client.post("/nodes", {"name": "ServerA"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "ServerA")
        self.assertTrue(Node.objects.filter(name="ServerA").exists())

    def test_missing_name_returns_400(self):
        response = self.client.post("/nodes", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    def test_blank_name_returns_400(self):
        response = self.client.post("/nodes", {"name": "   "}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_name_returns_400(self):
        Node.objects.create(name="ServerA")
        response = self.client.post("/nodes", {"name": "ServerA"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Node.objects.filter(name="ServerA").count(), 1)

    def test_list_nodes(self):
        Node.objects.create(name="ServerA")
        Node.objects.create(name="ServerB")
        response = self.client.get("/nodes")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([n["name"] for n in response.data], ["ServerA", "ServerB"])