import unittest

import _paths  # noqa: F401
import dino_agent


def run(status, *contents, first_ts=1.0):
    return {
        "agentSessionId": "s1",
        "status": status,
        "messages": [{"ts": first_ts + i, "role": "agent", "content": c} for i, c in enumerate(contents)],
    }


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def wait(states, seen=(), timeout=100):
    clock = Clock()
    queue = list(states)
    fetch = lambda: queue.pop(0) if len(queue) > 1 else queue[0]  # noqa: E731
    return dino_agent.wait_for_turn(fetch, set(seen), timeout, 5, sleep=clock.sleep, clock=clock)


class WaitForTurnTests(unittest.TestCase):
    def test_new_run_completes(self):
        result = wait([run("QUEUED"), run("RUNNING"), run("COMPLETED", "done")])
        self.assertEqual(result["status"], "COMPLETED")
        self.assertFalse(result["timed_out"])
        self.assertEqual([m["content"] for m in result["new_messages"]], ["done"])

    def test_stale_completed_from_previous_turn_is_not_the_answer(self):
        # After a follow-up the session still reports the last turn's COMPLETED for a moment.
        states = [run("COMPLETED", "old"), run("RUNNING", "old"), run("COMPLETED", "old", "new")]
        result = wait(states, seen=[1.0])
        self.assertEqual([m["content"] for m in result["new_messages"]], ["new"])

    def test_expired_ends_immediately(self):
        result = wait([run("EXPIRED")])
        self.assertEqual(result["status"], "EXPIRED")
        self.assertFalse(result["timed_out"])

    def test_stopped_after_turn_started(self):
        result = wait([run("RUNNING"), run("STOPPED")])
        self.assertEqual(result["status"], "STOPPED")
        self.assertFalse(result["timed_out"])

    def test_timeout(self):
        result = wait([run("RUNNING")], timeout=12)
        self.assertTrue(result["timed_out"])

    def test_user_messages_are_not_agent_output(self):
        state = run("COMPLETED", "answer")
        state["messages"].insert(0, {"ts": 0.5, "role": "user", "content": "question"})
        result = wait([state])
        self.assertEqual([m["content"] for m in result["new_messages"]], ["answer"])


class ExitCodeTests(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(dino_agent._result_exit_code({"status": "COMPLETED"}), 0)
        self.assertEqual(dino_agent._result_exit_code({"status": "FAILED"}), dino_agent.EXIT_RUN_FAILED)
        self.assertEqual(dino_agent._result_exit_code({"status": "EXPIRED"}), dino_agent.EXIT_RUN_FAILED)
        self.assertEqual(dino_agent._result_exit_code({"status": "RUNNING", "timed_out": True}), dino_agent.EXIT_TIMEOUT)

    def test_trigger_needs_agent_or_message(self):
        with self.assertRaises(ValueError):
            dino_agent.trigger_run(None, None)


if __name__ == "__main__":
    unittest.main()
