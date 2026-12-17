import os
import unittest
from unittest.mock import MagicMock, patch

os.environ["DB_STARTUP_RETRIES"] = "1"
os.environ["DB_RETRY_DELAY"] = "0"

import psycopg2
import app as chai


class ChaiStallTests(unittest.TestCase):
    def setUp(self):
        chai.app.config.update(TESTING=True, SECRET_KEY="test")
        self.client = chai.app.test_client()
        chai._initialized = True

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")

    @patch("app.connect_db", side_effect=psycopg2.OperationalError("offline"))
    def test_database_unavailable(self, _connect):
        self.assertEqual(self.client.get("/health/db").status_code, 503)
        self.assertEqual(self.client.get("/").status_code, 503)

    def test_invalid_order_is_rejected(self):
        with patch("app.connect_db") as connect:
            response = self.client.post("/order", data={"customer_name": "  ", "menu_item_id": "1", "quantity": "0"})
            self.assertEqual(response.status_code, 302)
            connect.assert_not_called()

    @patch("app.connect_db")
    def test_order_is_saved(self, connect):
        conn = connect.return_value
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (1,)
        response = self.client.post("/order", data={"customer_name": "Asha", "menu_item_id": "1", "quantity": "2"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(cursor.execute.call_args.args[1], ("Asha", 2, 1))
        conn.close.assert_called_once()

    @patch("app.connect_db")
    def test_initialization_seeds_menu(self, connect):
        chai._initialized = False
        self.assertTrue(chai.initialize_db())
        cursor = connect.return_value.cursor.return_value.__enter__.return_value
        self.assertEqual([item[0] for item in cursor.executemany.call_args.args[1]], ["Masala Chai", "Ginger Chai", "Elaichi Chai", "Chocolate Chai"])


if __name__ == "__main__":
    unittest.main()
