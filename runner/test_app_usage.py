"""Exercise App Server usage collection with synthetic JSON-RPC messages."""

import json
import unittest

from .app_usage import TURN_COMPLETED, USAGE_UPDATED, UsageMonitor


def usage(input_tokens, output_tokens, *, cached=0, reasoning=0, thread="thread-1", turn="turn-1"):
    return {
        "jsonrpc": "2.0",
        "method": USAGE_UPDATED,
        "params": {
            "threadId": thread,
            "turnId": turn,
            "tokenUsage": {
                "total": {
                    "inputTokens": input_tokens,
                    "cachedInputTokens": cached,
                    "cacheWriteInputTokens": 7,
                    "outputTokens": output_tokens,
                    "reasoningOutputTokens": reasoning,
                    "totalTokens": input_tokens + output_tokens,
                },
                "last": {
                    "inputTokens": 3,
                    "cachedInputTokens": 1,
                    "outputTokens": 2,
                    "reasoningOutputTokens": 1,
                    "totalTokens": 5,
                },
                "modelContextWindow": 1000,
            },
        },
    }


def terminal(status="completed", *, thread="thread-1", turn="turn-1"):
    return {
        "jsonrpc": "2.0",
        "method": TURN_COMPLETED,
        "params": {"threadId": thread, "turn": {"id": turn, "status": status, "items": []}},
    }


class UsageMonitorTest(unittest.TestCase):
    def setUp(self):
        self.monitor = UsageMonitor("thread-1", token_limit=100)
        self.monitor.start_turn("turn-1")

    def test_cumulative_updates_replays_and_inner_counts(self):
        initial = usage(50, 20, cached=15, reasoning=11)
        newer = usage(70, 30, cached=25, reasoning=16)
        raw = json.dumps(newer)
        self.assertEqual(self.monitor.observe(initial), "usage")
        self.assertEqual(self.monitor.observe(newer), "usage")
        self.assertEqual(self.monitor.observe(newer), "duplicate")
        self.assertEqual(self.monitor.observe(initial), "stale")
        self.assertEqual(json.dumps(newer), raw)
        self.assertTrue(self.monitor.limit_reached)
        self.assertEqual(self.monitor.observed_tokens, 100)
        report = self.monitor.report()
        self.assertEqual(report["latest_update_delta_tokens"], 30)
        self.assertEqual(report["last_observed_usage"], {
            "input_tokens_total": 70, "input_tokens_cached": 25, "output_tokens_total": 30,
            "reasoning_tokens_reported": 16, "total_tokens": 100,
        })
        self.assertIsNone(report["total_tokens"])

    def test_other_threads_and_unregistered_turns_are_ignored(self):
        self.monitor.observe(usage(10, 5))
        self.assertEqual(self.monitor.observe(usage(100, 30, thread="other")), "ignored")
        self.assertEqual(self.monitor.observe(usage(100, 30, turn="other")), "ignored")
        self.assertEqual(self.monitor.observe(terminal(thread="other")), "ignored")
        self.assertEqual(self.monitor.observe(terminal(turn="other")), "ignored")
        self.assertFalse(self.monitor.limit_reached)
        report = self.monitor.report(final_usage_evidence="mock report")
        self.assertIsNone(report["turn_status"])
        self.assertIsNone(report["total_tokens"])
        self.assertEqual(report["last_observed_tokens"], 15)

    def test_missing_notifications_have_no_total_even_after_turn_completion(self):
        self.assertEqual(self.monitor.observe(terminal()), "terminal")
        report = self.monitor.report(final_usage_evidence="mock report")
        self.assertEqual(report["turn_status"], "completed")
        self.assertIsNone(report["total_tokens"])
        self.assertIsNone(report["last_observed_tokens"])
        self.assertIsNone(report["token_overrun"])

    def test_partial_and_inconsistent_notifications_preserve_observed_lower_bound(self):
        self.monitor.observe(usage(80, 35))
        incomplete = usage(90, 45)
        del incomplete["params"]["tokenUsage"]["total"]["outputTokens"]
        self.assertEqual(self.monitor.observe(incomplete), "invalid")
        inconsistent = usage(90, 45)
        inconsistent["params"]["tokenUsage"]["total"]["totalTokens"] += 1
        self.assertEqual(self.monitor.observe(inconsistent), "invalid")
        self.assertEqual(self.monitor.observe(usage(79, 36)), "invalid")
        self.monitor.observe(terminal())
        partial = self.monitor.report(final_usage_evidence="mock report")
        self.assertIsNone(partial["total_tokens"])
        self.assertEqual(partial["last_observed_tokens"], 115)
        self.assertEqual(partial["observed_token_overrun"], 15)
        self.assertIsNone(partial["token_overrun"])

        without_breakdown = usage(90, 45)
        del without_breakdown["params"]["tokenUsage"]["total"]["cachedInputTokens"]
        del without_breakdown["params"]["tokenUsage"]["total"]["reasoningOutputTokens"]
        self.assertEqual(self.monitor.observe(without_breakdown), "usage")
        complete = self.monitor.report(final_usage_evidence="mock final snapshot")
        self.assertEqual(complete["total_tokens"], 135)
        self.assertIsNone(complete["input_tokens_cached"])
        self.assertIsNone(complete["reasoning_tokens_reported"])

    def test_forced_stop_without_terminal_preserves_partial_usage_and_delta(self):
        self.monitor.observe(usage(70, 31))
        self.monitor.mark_stop_requested()
        self.monitor.observe(usage(75, 36))
        self.monitor.mark_stop_requested()
        report = self.monitor.report()
        self.assertIsNone(report["total_tokens"])
        self.assertEqual(report["last_observed_tokens"], 111)
        self.assertEqual(report["tokens_at_stop_request"], 101)
        self.assertEqual(report["observed_finalization_delta_tokens"], 10)
        self.assertIsNone(report["finalization_delta_tokens"])
        self.assertIsNone(report["token_overrun"])
        self.assertEqual(report["observed_token_overrun"], 11)

    def test_interrupted_turn_can_be_finalized_after_usage_is_drained(self):
        self.monitor.observe(usage(72, 28))
        self.monitor.mark_stop_requested()
        self.monitor.observe(terminal("interrupted"))
        self.monitor.observe(usage(81, 32))
        self.assertIsNone(self.monitor.report()["total_tokens"])
        report = self.monitor.report(final_usage_evidence="mock end-of-request usage record")
        self.assertEqual(report["turn_status"], "interrupted")
        self.assertEqual(report["tokens_at_stop_request"], 100)
        self.assertEqual(report["total_tokens"], 113)
        self.assertEqual(report["finalization_delta_tokens"], 13)
        self.assertEqual(report["token_overrun"], 13)

    def test_normal_completion_waits_for_external_coverage_evidence(self):
        self.monitor.observe(usage(75, 15))
        self.assertEqual(self.monitor.observe(terminal()), "terminal")
        self.monitor.observe(usage(76, 23, cached=20, reasoning=11))
        self.assertEqual(self.monitor.observe(terminal()), "duplicate")
        self.assertIsNone(self.monitor.report()["total_tokens"])
        report = self.monitor.report(final_usage_evidence="mock final usage coverage record")
        self.assertEqual(report["turn_status"], "completed")
        self.assertEqual(report["total_tokens"], 99)
        self.assertEqual(report["tokens_at_turn_completion"], 90)
        self.assertEqual(report["finalization_delta_tokens"], 9)
        self.assertEqual(report["reasoning_tokens_reported"], 11)
        self.assertEqual(report["token_overrun"], 0)
        self.assertIsNone(report["last_observed_tokens"])

    def test_multiple_registered_turns_hold_thread_totals(self):
        self.monitor.observe(usage(6, 4))
        with self.assertRaisesRegex(ValueError, "no terminal notification"):
            self.monitor.start_turn("turn-2")
        self.monitor.observe(terminal())
        self.monitor.start_turn("turn-2")
        self.monitor.start_turn("turn-2")
        self.monitor.observe(usage(80, 20, turn="turn-2"))
        self.assertEqual(self.monitor.observe(usage(6, 4)), "stale")
        self.assertEqual(self.monitor.observe(terminal(turn="turn-2")), "terminal")
        report = self.monitor.report(final_usage_evidence="mock two-turn coverage")
        self.assertEqual(report["turn_id"], "turn-2")
        self.assertEqual(report["last_usage_turn_id"], "turn-2")
        self.assertEqual(report["total_tokens"], 100)
        self.assertEqual(report["latest_update_delta_tokens"], 90)
        self.assertTrue(report["limit_reached"])

        self.monitor.start_turn("turn-3")
        self.monitor.observe(terminal(turn="turn-3"))
        report = self.monitor.report(final_usage_evidence="mock three-turn coverage")
        self.assertIsNone(report["total_tokens"])
        self.assertEqual(report["last_observed_tokens"], 100)
        self.monitor.observe(usage(80, 20, turn="turn-3"))
        self.assertEqual(self.monitor.report(final_usage_evidence="mock final snapshot")["total_tokens"], 100)

    def test_zero_reported_usage_is_distinct_from_missing_usage(self):
        self.monitor.observe(usage(0, 0))
        self.monitor.observe(terminal())
        self.assertEqual(self.monitor.report()["last_observed_tokens"], 0)
        report = self.monitor.report(final_usage_evidence="mock zero usage")
        self.assertEqual(report["total_tokens"], 0)
        self.assertEqual(report["finalization_delta_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
