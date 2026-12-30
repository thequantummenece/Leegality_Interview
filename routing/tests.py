from datetime import datetime, timezone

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

class DeleteTests(APITestCase):
    def setUp(self):
        self.a = Node.objects.create(name="ServerA")
        self.b = Node.objects.create(name="ServerB")
        self.edge = Edge.objects.create(source=self.a, destination=self.b, latency=5)

    def test_delete_node_removes_its_edges(self):
        response = self.client.delete(f"/nodes/{self.a.pk}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Edge.objects.exists())

    def test_delete_node_keeps_history(self):
        RouteQuery.objects.create(source="ServerA", destination="ServerB", total_latency=5, path=["ServerA", "ServerB"])
        self.client.delete(f"/nodes/{self.a.pk}")
        self.assertEqual(RouteQuery.objects.count(), 1)

    def test_delete_unknown_node_returns_404(self):
        self.assertEqual(self.client.delete("/nodes/999").status_code, 404)

    def test_delete_edge(self):
        response = self.client.delete(f"/edges/{self.edge.pk}")
        self.assertEqual(response.status_code, 204)
        self.assertTrue(Node.objects.filter(pk=self.a.pk).exists())

    def test_delete_unknown_edge_returns_404(self):
        self.assertEqual(self.client.delete("/edges/999").status_code, 404)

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

class RouteHistoryTests(APITestCase):
    def setUp(self):
        def make(source, destination, when):
            query = RouteQuery.objects.create(
                source=source, destination=destination, total_latency=1.0, path=[source, destination]
            )
            # auto_now_add ignores values passed to create(), so set the time afterwards.
            RouteQuery.objects.filter(pk=query.pk).update(created_at=when)

        make("ServerA", "ServerD", datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc))
        make("ServerB", "ServerC", datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc))
        make("ServerA", "ServerC", datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc))

    def get(self, query=""):
        return self.client.get(f"/routes/history{query}")

    def test_lists_all_newest_first(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual([q["destination"] for q in response.data], ["ServerC", "ServerC", "ServerD"])

    def test_filter_by_source(self):
        response = self.get("?source=ServerA")
        self.assertEqual(len(response.data), 2)

    def test_filter_by_destination(self):
        response = self.get("?destination=ServerD")
        self.assertEqual(len(response.data), 1)

    def test_limit(self):
        response = self.get("?limit=1")
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["source"], "ServerA")

    def test_bad_limit_returns_400(self):
        for value in ["0", "abc"]:
            self.assertEqual(self.get(f"?limit={value}").status_code, 400)

    def test_date_range_includes_whole_last_day(self):
        response = self.get("?date_from=2026-12-10&date_to=2026-12-15")
        self.assertEqual([q["source"] for q in response.data], ["ServerB"])

    def test_reversed_date_range_returns_400(self):
        self.assertEqual(self.get("?date_from=2026-12-30&date_to=2026-12-01").status_code, 400)