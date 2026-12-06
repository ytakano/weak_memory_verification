import unittest

from fifo import EMPTY, check_history


def invoke(actor, op, value=None):
    return {"event": "invoke", "actor": actor, "op": op, "value": value}


def returned(actor, value=None):
    return {"event": "return", "actor": actor, "value": value}


def cutoff(actor, iterations=256):
    return {"event": "cutoff", "actor": actor, "iterations": iterations}


class FifoHistoryTests(unittest.TestCase):
    def test_smoke_histories(self):
        empty = [invoke(0, "dequeue"), returned(0, EMPTY)]
        normal = []
        for value in range(16):
            actor = value % 2
            normal.extend((invoke(actor, "enqueue", value), returned(actor)))
        for value in range(16):
            actor = value % 2
            normal.extend((invoke(actor, "dequeue"), returned(actor, value)))
        self.assertTrue(check_history(empty)["linearizable"])
        self.assertTrue(check_history(normal)["linearizable"])

    def test_real_time_forbids_empty_after_completed_enqueue(self):
        history = [invoke(0, "enqueue", 0), returned(0),
                   invoke(1, "dequeue"), returned(1, EMPTY)]
        result = check_history(history)
        self.assertFalse(result["linearizable"])
        self.assertEqual(result["first_bad_prefix"], 4)

    def test_overlapping_enqueue_allows_empty(self):
        history = [invoke(0, "enqueue", 0), invoke(1, "dequeue"),
                   returned(0), returned(1, EMPTY)]
        result = check_history(history)
        self.assertTrue(result["linearizable"])
        self.assertEqual([event["call"] for event in result["order"]], [1, 0])

    def test_returned_value_must_be_head(self):
        history = [invoke(0, "enqueue", 0), returned(0),
                   invoke(1, "enqueue", 1), returned(1),
                   invoke(0, "dequeue"), returned(0, 1)]
        self.assertFalse(check_history(history)["linearizable"])

    def test_pending_enqueue_can_explain_returned_value(self):
        history = [invoke(0, "enqueue", 0), cutoff(0),
                   invoke(1, "dequeue"), returned(1, 0)]
        result = check_history(history)
        self.assertTrue(result["linearizable"])
        self.assertEqual(result["omitted_pending"], [])
        self.assertEqual([event["call"] for event in result["order"]], [0, 1])

    def test_pending_dequeue_can_take_head(self):
        history = [invoke(1, "enqueue", 0), returned(1), invoke(0, "dequeue"),
                   cutoff(0), invoke(1, "dequeue"), returned(1, EMPTY)]
        result = check_history(history)
        self.assertTrue(result["linearizable"])
        self.assertEqual(result["order"][1], {"call": 1, "value": 0})

    def test_pending_enqueue_can_be_omitted(self):
        history = [invoke(0, "enqueue", 0), cutoff(0),
                   invoke(1, "dequeue"), returned(1, EMPTY)]
        result = check_history(history)
        self.assertTrue(result["linearizable"])
        self.assertEqual(result["omitted_pending"], [0])

    def test_cutoff_validation(self):
        with self.assertRaisesRegex(ValueError, "invalid iteration cutoff"):
            check_history([invoke(0, "dequeue"), cutoff(0, 255)])
        with self.assertRaisesRegex(ValueError, "actor already suspended"):
            check_history([invoke(0, "dequeue"), cutoff(0), returned(0, EMPTY)])

    def test_unknown_returned_value_is_a_violation(self):
        history = [invoke(0, "dequeue"), returned(0, 32)]
        self.assertFalse(check_history(history)["linearizable"])

    def test_reused_ids_and_excess_calls_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "reused enqueue ID"):
            check_history([invoke(0, "enqueue", 0), returned(0), invoke(1, "enqueue", 0)])
        with self.assertRaisesRegex(ValueError, "call limit exceeded"):
            check_history([invoke(0, "dequeue"), returned(0, EMPTY)] * 9)


if __name__ == "__main__":
    unittest.main()
