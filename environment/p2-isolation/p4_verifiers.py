"""Collect amendment 03 measurements around the fixed P3 verifier routes."""

import errno
import time

from p3_verifiers import P3VerificationBroker
from smoke import inspect, memory_snapshot
from runner.codex_launch import write_json


ROUTES = {
    "verify_loom": "Rust model with Loom",
    "verify_miri_genmc": "Rust model through Miri-GenMC",
    "verify_genmc_c": "C model through LLVM and GenMC",
    "verify_dartagnan": "C model through LLVM and Dartagnan RC11",
}


def reading(cgroup):
    try:
        return memory_snapshot(cgroup)
    except OSError as error:
        if error.errno not in (errno.ENOENT, errno.ENODEV):
            raise
        return None


class P4VerificationBroker(P3VerificationBroker):
    resource_evidence = None

    def _run(self, operation, bound, source, archive, scratch):
        self.resource_evidence = archive / "resource-sample.json"
        try:
            result = super()._run(operation, bound, source, archive, scratch)
            return result | {"input_route": ROUTES[operation]}
        finally:
            self.resource_evidence = None

    def save_sample(self, sample):
        if self.resource_evidence is not None:
            write_json(self.resource_evidence, sample)

    def _monitor(self, docker, container, control, cgroup, before):
        if self.limits["wall_seconds"] is not None or self.limits["cpu_seconds"] is not None:
            raise ValueError("P4 verifier time limits must be disabled")
        started = time.monotonic()
        cancelled = self._cancelled.is_set()
        if not cancelled:
            (control / "start").touch()

        last, sampled_at = None, None
        next_checkpoint = started
        state = inspect(docker, container, ".State")
        while state["Running"]:
            sample = reading(cgroup)
            if sample is not None:
                last, sampled_at = sample, time.monotonic()
                self._active_cpu = (sample["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1e6
                if sampled_at >= next_checkpoint:
                    self.save_sample({
                        "memory_peak_coverage": "last_sample",
                        "last_observed_peak_memory_bytes": last["memory.peak"],
                        "last_observed_tool_cpu_seconds": self._active_cpu,
                        "elapsed_seconds_at_last_sample": sampled_at - started,
                        "cgroup_last_sample": last,
                        "cgroup_before": before,
                    })
                    next_checkpoint = sampled_at + 1
            if self._cancelled.is_set():
                docker("kill", "--signal", "KILL", container)
                cancelled = True
            else:
                time.sleep(0.05)
            state = inspect(docker, container, ".State")

        ended = time.monotonic()
        final = reading(cgroup)
        if final is not None:
            last, sampled_at = final, time.monotonic()
        coverage = "complete" if final is not None else "last_sample" if last is not None else "missing"
        cpu_delta = None if last is None else (last["cpu.stat"]["usage_usec"] - before["cpu.stat"]["usage_usec"]) / 1e6
        result = {
            "exit_code": state["ExitCode"], "oom_killed": state["OOMKilled"],
            "budget_trigger": "cancelled" if cancelled else None,
            "elapsed_seconds": ended - started,
            "elapsed_seconds_at_last_sample": None if sampled_at is None else sampled_at - started,
            "tool_cpu_seconds": cpu_delta if final is not None else None,
            "last_observed_tool_cpu_seconds": cpu_delta,
            "peak_memory_bytes": None if final is None else final["memory.peak"],
            "last_observed_peak_memory_bytes": None if last is None else last["memory.peak"],
            "memory_peak_coverage": coverage,
            "cgroup_last_sample": last,
            "cgroup_post_exit": final,
            "cgroup_before": before,
        }
        self.save_sample(result)
        return result
