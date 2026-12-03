"""Offline regression: an idle Phase 3 restore is never reported as success.

A missing final ``DLMessageProcessMessage`` leaves ``mb.restore()`` waiting
forever after the last ``PercentComplete`` (real field report: pinned at 83%).
Cancelling that wait and reporting 100% made the apply reboot the device with
the data never restored. The monitor must keep waiting instead.

Run: python -m unittest tools.test_restore_idle
"""
import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.exceptions.nugget_exception import NuggetException
from src.restore import restore


class _HangingMobilebackup2:
    """Restore service that emits progress and then never finishes."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def restore(self, *args, progress_callback=None, **kwargs):
        progress_callback(83.43793600341321)
        await asyncio.Event().wait()  # device stopped talking; no final message


class IdleRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_idle_restore_is_not_cancelled_into_success(self):
        clock = [0.0]
        progress = []

        class FakeAsyncio:
            """Model the 5 s poll cycle without sleeping in real time."""

            CancelledError = asyncio.CancelledError
            TimeoutError = asyncio.TimeoutError

            @staticmethod
            def create_task(coro):
                return asyncio.ensure_future(coro)

            @staticmethod
            async def wait(tasks, timeout=None):
                clock[0] += 5.0
                await asyncio.sleep(0)
                return set(), set(tasks)

            @staticmethod
            async def wait_for(awaitable, timeout=None):
                return await awaitable

        with patch.object(restore, "asyncio", FakeAsyncio), \
                patch.object(restore, "time",
                             SimpleNamespace(monotonic=lambda: clock[0])), \
                patch.object(restore, "_start_mobilebackup2",
                             lambda client: _HangingMobilebackup2()), \
                patch.dict(os.environ,
                           {"GOLDENNUGGET_RESTORE_IDLE_SEC": "1"}):
            task = asyncio.ensure_future(
                restore._restore_protective_backup(
                    None, "/tmp/backup", "UDID", False, progress.append))
            # 400 modelled poll cycles == ~33 min of an idle restore.
            for _ in range(400):
                await asyncio.sleep(0)
            self.assertFalse(
                task.done(),
                "restore was reported complete while the device never sent "
                "its final DLMessageProcessMessage")
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        self.assertEqual(progress, [83.43793600341321])
        self.assertNotIn(100, progress)


def _stall_harness(progress=()):
    """Model the 5 s poll cycle without sleeping in real time."""
    clock = [0.0]

    class FakeAsyncio:
        CancelledError = asyncio.CancelledError
        TimeoutError = asyncio.TimeoutError

        @staticmethod
        def create_task(coro):
            return asyncio.ensure_future(coro)

        @staticmethod
        async def wait(tasks, timeout=None):
            clock[0] += 5.0
            await asyncio.sleep(0)
            return set(), set(tasks)

        @staticmethod
        async def wait_for(awaitable, timeout=None):
            return await awaitable

    patches = (
        patch.object(restore, "asyncio", FakeAsyncio),
        patch.object(restore, "time",
                     SimpleNamespace(monotonic=lambda: clock[0])),
        patch.object(restore, "_start_mobilebackup2",
                     lambda client: _HangingMobilebackup2()),
        patch.dict(os.environ,
                   {"GOLDENNUGGET_RESTORE_IDLE_SEC": "1",
                    "GOLDENNUGGET_RESTORE_STALL_ASK_SEC": "20"}),
    )
    return patches


class RestoreStallPromptTests(unittest.IsolatedAsyncioTestCase):
    """A stalled restore asks the user instead of deciding for them."""

    def _prompt(self, decisions, prompts):
        def prompt(title, text):
            prompts.append((title, text))
            return decisions.pop(0) if decisions else "resume"
        return prompt

    async def _start(self, decisions):
        prompts = []
        patches = _stall_harness()
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        task = asyncio.ensure_future(restore._restore_protective_backup(
            None, "/tmp/backup", "UDID", False, lambda value: None,
            prompt_choice=self._prompt(decisions, prompts)))
        for _ in range(120):
            await asyncio.sleep(0)
        return task, prompts

    async def test_resume_keeps_waiting_through_the_stall(self):
        task, prompts = await self._start([])
        self.assertFalse(task.done())
        self.assertTrue(prompts, "a stalled restore must ask the user")
        self.assertIn("stalled", prompts[0][0].lower())
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_abort_stops_the_restore(self):
        task, prompts = await self._start(["abort"])
        self.assertTrue(prompts)
        with self.assertRaises(NuggetException) as caught:
            await task
        self.assertIn("stalled", str(caught.exception).lower())


class StallPromptSwitchTests(unittest.TestCase):
    """The stall prompt offers the other backend as a third choice."""

    def test_switch_option_reaches_the_dialog(self):
        seen = {}

        def prompt(title, text, switch_label=None):
            seen.update(title=title, text=text, switch=switch_label)
            return "switch"

        decision = restore._ask_restore_stall(
            prompt, 83, 312, "Switch to idevicebackup2")
        self.assertEqual(decision, "switch")
        self.assertEqual(seen["switch"], "Switch to idevicebackup2")
        self.assertIn("Switch to idevicebackup2", seen["text"])

    def test_two_way_prompt_still_gets_an_answer(self):
        # A CLI / older callback takes no third argument.
        decision = restore._ask_restore_stall(
            lambda title, text: "resume", 83, 312, "Switch")
        self.assertEqual(decision, "resume")

    def test_no_switch_label_means_no_switch_offer(self):
        seen = {}

        def prompt(title, text, switch_label=None):
            seen.update(text=text, switch=switch_label)
            return "resume"

        restore._ask_restore_stall(prompt, 83, 312)
        self.assertIsNone(seen["switch"])
        self.assertNotIn("Switch", seen["text"])


class UnexpectedRestoreFailurePromptTests(unittest.IsolatedAsyncioTestCase):
    """Failures outside the Find My / lock / connection set ask the user."""

    class _Service:
        def __init__(self, failures):
            self.failures = failures

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def restore(self, *args, progress_callback=None, **kwargs):
            if self.failures:
                self.failures -= 1
                raise RuntimeError("appleseed exploded")
            progress_callback(100)

    def _control(self):
        class Control:
            def get(self):
                return self

            def finish(self):
                pass

            async def wait_for_retry(self):
                await asyncio.sleep(0)
        return Control()

    def _patch(self, failures, decisions, prompts):
        def prompt(title, text):
            prompts.append((title, text))
            return decisions.pop(0) if decisions else "abort"

        service = self._Service(failures)
        patches = (
            patch("src.restore.find_my_wait.current_find_my_wait",
                  self._control()),
            patch.object(restore, "_start_mobilebackup2",
                         lambda client: service),
            patch.object(restore, "asyncio",
                         SimpleNamespace(
                             CancelledError=asyncio.CancelledError,
                             sleep=asyncio.sleep,
                             create_task=asyncio.ensure_future,
                             wait=asyncio.wait,
                             wait_for=asyncio.wait_for)),
        )
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        return prompt

    async def test_abort_is_offered_and_ends_the_restore(self):
        prompts = []
        prompt = self._patch(1, ["abort"], prompts)
        with self.assertRaises(NuggetException):
            await restore._restore_protective_backup(
                None, "/tmp/backup", "UDID", False, lambda value: None,
                prompt_choice=prompt)
        self.assertTrue(prompts)
        self.assertIn("RuntimeError", prompts[0][1])

    async def test_resume_retries_the_restore(self):
        prompts = []
        prompt = self._patch(1, ["resume"], prompts)
        await asyncio.wait_for(
            restore._restore_protective_backup(
                None, "/tmp/backup", "UDID", False, lambda value: None,
                prompt_choice=prompt),
            timeout=10)
        self.assertEqual(len(prompts), 1)


if __name__ == "__main__":
    unittest.main()
