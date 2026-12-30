from rest_framework import status
from rest_framework.test import APITestCase
from django.test import SimpleTestCase

from .models import Node, Edge, RouteQuery
from .graph import shortest_path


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


class EdgeTests(APITestCase):
    def setUp(self):
        Node.objects.create(name="ServerA")
        Node.objects.create(name="ServerB")

    def post_edge(self, source="ServerA", destination="ServerB", latency=12.5):
        data = {"source": source, "destination": destination, "latency": latency}
        return self.client.post("/edges", data, format="json")

    def test_create_edge(self):
        response = self.post_edge()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["source"], "ServerA")
        self.assertEqual(response.data["latency"], 12.5)

    def test_zero_and_negative_latency_return_400(self):
        for latency in [0, -5]:
            self.assertEqual(self.post_edge(latency=latency).status_code, 400)
        self.assertEqual(Edge.objects.count(), 0)

    def test_unknown_node_returns_400(self):
        self.assertEqual(self.post_edge(destination="ServerZ").status_code, 400)

    def test_missing_destination_returns_400(self):
        response = self.client.post("/edges", {"source": "ServerA", "latency": 5}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_edge_returns_400(self):
        self.post_edge()
        self.assertEqual(self.post_edge(latency=3).status_code, 400)
        self.assertEqual(Edge.objects.count(), 1)

    def test_self_loop_returns_400(self):
        self.assertEqual(self.post_edge(destination="ServerA").status_code, 400)

    def test_reverse_direction_is_a_separate_edge(self):
        self.post_edge()
        self.assertEqual(self.post_edge(source="ServerB", destination="ServerA").status_code, 201)


class ShortestPathTests(SimpleTestCase):
    EDGES = [("A", "B", 12.5), ("B", "D", 10.9), ("A", "C", 15), ("C", "D", 20)]

    def test_example_graph(self):
        total, path = shortest_path(self.EDGES, "A", "D")
        self.assertAlmostEqual(total, 23.4)
        self.assertEqual(path, ["A", "B", "D"])

    def test_two_hops_beat_slow_direct_edge(self):
        edges = [("Delhi", "Noida", 20), ("Noida", "Gurgaon", 30), ("Delhi", "Gurgaon", 70)]
        total, path = shortest_path(edges, "Delhi", "Gurgaon")
        self.assertEqual(total, 50)
        self.assertEqual(path, ["Delhi", "Noida", "Gurgaon"])

    def test_no_path_returns_none(self):
        self.assertIsNone(shortest_path(self.EDGES, "A", "Z"))

    def test_edges_are_one_way(self):
        self.assertIsNone(shortest_path([("B", "A", 5)], "A", "B"))

    def test_same_source_and_destination(self):
        self.assertEqual(shortest_path(self.EDGES, "A", "A"), (0.0, ["A"]))

class ShortestRouteTests(APITestCase):
    def setUp(self):
        a, b, c, d = (Node.objects.create(name=n) for n in ["ServerA", "ServerB", "ServerC", "ServerD"])
        Node.objects.create(name="Island")
        Edge.objects.create(source=a, destination=b, latency=12.5)
        Edge.objects.create(source=b, destination=d, latency=10.9)
        Edge.objects.create(source=a, destination=c, latency=15)
        Edge.objects.create(source=c, destination=d, latency=20)

    def ask(self, source="ServerA", destination="ServerD"):
        return self.client.post("/routes/shortest", {"source": source, "destination": destination}, format="json")

    def test_returns_shortest_path(self):
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"total_latency": 23.4, "path": ["ServerA", "ServerB", "ServerD"]})

    def test_successful_query_is_saved_to_history(self):
        self.ask()
        query = RouteQuery.objects.get()
        self.assertEqual(query.path, ["ServerA", "ServerB", "ServerD"])

    def test_no_path_returns_404_and_is_not_saved(self):
        response = self.ask(destination="Island")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"], "No path exists between ServerA and Island")
        self.assertEqual(RouteQuery.objects.count(), 0)

    def test_unknown_node_returns_400(self):
        self.assertEqual(self.ask(destination="Nowhere").status_code, 400)

    def test_missing_field_returns_400(self):
        response = self.client.post("/routes/shortest", {"source": "ServerA"}, format="json")
        self.assertEqual(response.status_code, 400)