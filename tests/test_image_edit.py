import base64
from email import policy
from email.parser import BytesParser
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/parler-use/scripts/parler.py"
spec = importlib.util.spec_from_file_location("parler", SCRIPT)
parler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parler)

# Small synthetic RGBA PNG fixture, with no personal photo data.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLttAAAAABJRU5ErkJggg==")


class ImageEdit(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / "source.png"
        self.source.write_bytes(PNG)
        self.reference = self.root / "reference.png"
        self.reference.write_bytes(PNG)
        self.output = self.root / "result.png"
        self.args = ["image-edit", "--image", str(self.source), "--model", "test-image",
                     "--prompt", "Change background", "--out", str(self.output)]

    def run_cli(self, extra=()):
        with patch.object(sys, "argv", [str(SCRIPT), *self.args, *extra]), \
             patch("sys.stdout", new_callable=io.StringIO) as stdout, \
             patch("sys.stderr", new_callable=io.StringIO) as stderr:
            code = parler.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_dry_run_does_not_read_credentials_or_contact_service(self):
        with patch.object(parler, "require_key") as key, patch.object(parler, "request_json") as request:
            code, stdout, _ = self.run_cli(["--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["endpoint"], "/v1/images/edits")
        key.assert_not_called()
        request.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_edit_checks_model_and_sends_ordered_multipart_images(self):
        with patch.object(parler, "require_key", return_value="fixture-key"), \
             patch.object(parler, "request_json", side_effect=[
                 {"data": [{"id": "test-image"}]},
                 {"data": [{"b64_json": base64.b64encode(PNG).decode()}]},
             ]) as request:
            code, _, stderr = self.run_cli(["--image", str(self.reference), "--mask", str(self.source)])
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.output.read_bytes(), PNG)
        self.assertEqual(request.call_args_list[0].args[0], parler.API_URL + "/v1/models")
        call = request.call_args_list[1]
        self.assertEqual(call.args[0], parler.API_URL + "/v1/images/edits")
        self.assertEqual(call.kwargs["api_key"], "fixture-key")
        body, content_type = call.kwargs["multipart"]
        message = BytesParser(policy=policy.default).parsebytes(
            f"Content-Type: {content_type}\r\n\r\n".encode() + body)
        files = [part for part in message.iter_parts() if part.get_filename()]
        self.assertEqual([part.get_param("name", header="Content-Disposition") for part in files],
                         ["image[]", "image[]", "mask"])
        self.assertEqual([part.get_payload(decode=True) for part in files], [PNG, PNG, PNG])
        self.assertNotIn(str(self.root).encode(), body)

    def test_unavailable_model_does_not_submit_edit(self):
        with patch.object(parler, "require_key", return_value="fixture-key"), \
             patch.object(parler, "request_json", return_value={"data": []}) as request:
            code, _, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(request.call_count, 1)
        self.assertFalse(self.output.exists())

    def test_output_collision_is_rejected_before_network(self):
        self.output.write_bytes(b"existing")
        with patch.object(parler, "request_json") as request:
            code, _, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(self.output.read_bytes(), b"existing")
        request.assert_not_called()

    def test_url_response_does_not_forward_auth(self):
        response = io.BytesIO(PNG)
        with patch.object(parler.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = response
            data = parler.decode_edited_image({"data": [{"url": "https://example.test/result.png"}]}, 30)
        self.assertEqual(data, PNG)
        request = opener.return_value.open.call_args.args[0]
        self.assertFalse(request.has_header("Authorization"))

    def test_http_request_has_multipart_header_and_bearer_key(self):
        with patch.object(parler.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(b'{"data":[]}')
            parler.request_json(parler.API_URL + "/v1/images/edits",
                                api_key="fixture-key", multipart=(b"fixture", "multipart/form-data; boundary=fixture"),
                                timeout=123)
        call = opener.return_value.open.call_args
        self.assertEqual(call.kwargs["timeout"], 123)
        self.assertEqual(call.args[0].data, b"fixture")
        self.assertEqual(call.args[0].get_header("Authorization"), "Bearer fixture-key")
        self.assertEqual(call.args[0].get_header("Content-type"), "multipart/form-data; boundary=fixture")


if __name__ == "__main__":
    unittest.main()
