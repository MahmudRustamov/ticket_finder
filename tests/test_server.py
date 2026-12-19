import io
import json
import unittest
from unittest.mock import Mock

from server import handler_for


class FakeWorker:
    exit_code = None

    def poll(self):
        return self.exit_code


class HealthServerTests(unittest.TestCase):
    def test_health_reflects_worker_status(self):
        worker = FakeWorker()
        handler_type = handler_for(worker)
        for exit_code, status, expected in [(None, 200, "ok"), (1, 503, "stopped")]:
            worker.exit_code = exit_code
            handler = handler_type.__new__(handler_type)
            handler.path = "/health"
            handler.wfile = io.BytesIO()
            handler.send_response = Mock()
            handler.send_header = Mock()
            handler.end_headers = Mock()
            handler.do_GET()
            handler.send_response.assert_called_once_with(status)
            self.assertEqual(json.loads(handler.wfile.getvalue()), {"status": expected})

    def test_other_paths_return_404(self):
        handler_type = handler_for(FakeWorker())
        handler = handler_type.__new__(handler_type)
        handler.path = "/"
        handler.send_error = Mock()
        handler.do_GET()
        handler.send_error.assert_called_once_with(404)


if __name__ == "__main__":
    unittest.main()
