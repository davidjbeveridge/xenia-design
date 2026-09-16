import io
import json
import tempfile
import unittest
from pathlib import Path
import sys
import types

RUNTIME = Path(__file__).parents[1] / "skills/xenia-design-director"
sys.path.insert(0, str(RUNTIME))
# The contracts worker may be editing the package initializer concurrently;
# load these independent runtime modules without requiring that initializer.
if "runtime" not in sys.modules:
    package = types.ModuleType("runtime"); package.__path__ = [str(RUNTIME / "runtime")]
    sys.modules["runtime"] = package

from runtime.models import ModelRequest
from runtime.packets import (AdapterError, HostAdapter, PacketOverflow, OllamaAdapter,
                              build_context_packet, choose_route, model_visible_payload, packet_hash)


class Response:
    def __init__(self, data): self.data = data
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit=-1): return self.data[:limit] if limit >= 0 else self.data


class RuntimePacketTests(unittest.TestCase):
    def test_packet_is_reproducible_and_hashes_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
            p = build_context_packet(root, [{"path": "a.txt", "start_line": 2, "end_line": 2}],
                                     "do x", ["keep y"], {"format": "json"}, ["check"])
            self.assertEqual(p["packet_hash"], packet_hash(p))
            self.assertEqual(p["snippets"][0]["text"], "two\n")
            self.assertTrue(p["snippets"][0]["untrusted"])

    def test_escape_and_overflow_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "a").write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError): build_context_packet(root, ["../a"], "x", [], {}, [])
            with self.assertRaises(PacketOverflow): build_context_packet(root, ["a"], "x", [], {}, [], byte_budget=10)

    def test_policy_has_no_silent_fallback(self):
        self.assertEqual(choose_route(task="bounded coding").requested_model, "gpt-5.6-luna")
        self.assertEqual(choose_route(task="judgment").requested_model, "gpt-5.6-terra")
        with self.assertRaises(AdapterError): choose_route(task="frontier")

    def test_ollama_fake_transport_and_failure_cache(self):
        calls = []
        def transport(req, timeout):
            calls.append(req.full_url)
            if req.full_url.endswith("/api/tags"):
                return Response(b'{"models":[{"name":"luna"}]}')
            return Response(b'{"model":"luna","response":"ok","done":true,"eval_count":2,"prompt_eval_count":3}')
        adapter = OllamaAdapter(transport=transport)
        self.assertTrue(adapter.probe()["available"])
        result = adapter.complete(ModelRequest({"x": 1}, packet_hash({"x": 1}), "luna", "low"))
        self.assertEqual(result.text, "ok"); self.assertEqual(result.telemetry.total_tokens, 5)
        def unavailable(req, timeout): raise OSError("down")
        bad = OllamaAdapter(base_url="http://127.0.0.1:9", transport=unavailable)
        with self.assertRaises(AdapterError): bad.probe()
        with self.assertRaises(AdapterError): bad.probe()
        self.assertEqual(len(calls), 2)

    def test_complete_canonicalizes_prompt_and_caches_only_transport_unavailability(self):
        bodies = []
        def complete_transport(req, timeout):
            bodies.append(req.data)
            return Response(b'{"model":"local","response":"ok","done":true}')
        first = {"b": 1, "a": 2}; first_hash = packet_hash(first)
        second = {"a": 2, "b": 1}; second_hash = packet_hash(second)
        adapter = OllamaAdapter(base_url="http://127.0.0.1:12001", transport=complete_transport)
        adapter.complete(ModelRequest(first, first_hash, "local", "low"))
        adapter.complete(ModelRequest(second, second_hash, "local", "low"))
        self.assertEqual(first_hash, second_hash)
        self.assertEqual(bodies[0], bodies[1])
        self.assertEqual(json.loads(bodies[0])["prompt"], '{"a":2,"b":1}')

        unavailable_calls = []
        def unavailable(req, timeout):
            unavailable_calls.append(req.full_url); raise OSError("offline")
        down = OllamaAdapter(base_url="http://127.0.0.1:12002", transport=unavailable, failure_ttl=30)
        request = ModelRequest(first, first_hash, "local", "low")
        with self.assertRaisesRegex(AdapterError, "unavailable"): down.complete(request)
        with self.assertRaisesRegex(AdapterError, "cached unavailable"): down.complete(request)
        self.assertEqual(len(unavailable_calls), 1)

        malformed_calls = []
        def malformed(req, timeout):
            malformed_calls.append(req.full_url)
            return Response(b'{"model":"local","response":3,"done":true}')
        invalid = OllamaAdapter(base_url="http://127.0.0.1:12003", transport=malformed)
        with self.assertRaises(AdapterError): invalid.complete(request)
        with self.assertRaises(AdapterError): invalid.complete(request)
        self.assertEqual(len(malformed_calls), 2)

    def test_host_validates_hash_completion_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "a").write_text("x", encoding="utf-8")
            packet = build_context_packet(root, ["a"], "x", [], {}, [])
        host = HostAdapter(); req = host.emit_request(packet, model="luna")
        with self.assertRaises(AdapterError): host.accept_response(req, {"completed": False})
        with self.assertRaises(AdapterError): host.accept_response(req, {"completed": True, "packet_hash": "bad", "text": ""})
        with self.assertRaises(AdapterError): host.accept_response(req, {"completed": True, "packet_hash": req.packet_hash, "text": "", "telemetry": {"output_tokens": -1}})
        result = host.accept_response(req, {"completed": True, "packet_hash": req.packet_hash, "text": "ok", "telemetry": {"actual_model": None}})
        self.assertIsNone(result.telemetry.total_tokens)

    def test_strict_route_and_tokenizer_ceiling(self):
        with self.assertRaises(AdapterError): choose_route(task="bounded coding", requested_model="astra")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "a").write_text("x", encoding="utf-8")
            with self.assertRaises(PacketOverflow): build_context_packet(root, ["a"], "x", [], {}, [], tokenizer=lambda _: 17, target_tokens=8, ceiling_tokens=16)

    def test_counted_packet_persists_final_token_total_and_target_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "a").write_text("x", encoding="utf-8")
            packet = build_context_packet(root, ["a"], "x", [], {}, [], tokenizer=len, target_tokens=1, ceiling_tokens=16_000)
        encoded = json.dumps(model_visible_payload(packet), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(packet["budgets"]["token_counts"], len(encoded))
        self.assertEqual(packet["budgets"]["target_status"], "exceeds_target")
        self.assertEqual(packet["budgets"]["token_count_scope"], "model-visible-packet-v1")
        self.assertEqual(packet["packet_hash"], packet_hash(packet))


if __name__ == "__main__": unittest.main()
