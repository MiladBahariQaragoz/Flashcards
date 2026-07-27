"""
Unit tests for the foreground-window check used by the study time tracker.
"""

from backend.window_focus import is_app_foreground


class TestIsAppForeground:
    def test_true_when_the_foreground_window_belongs_to_this_app(self):
        assert is_app_foreground(query=lambda: 4242, self_pid=4242) is True

    def test_false_when_another_application_is_in_front(self):
        assert is_app_foreground(query=lambda: 99, self_pid=4242) is False

    def test_unknown_when_the_platform_cannot_answer(self):
        assert is_app_foreground(query=lambda: None, self_pid=4242) is None

    def test_unknown_when_the_platform_call_fails(self):
        def broken():
            raise OSError("no window manager")

        assert is_app_foreground(query=broken, self_pid=4242) is None

    def test_unknown_when_no_window_is_in_front(self):
        # GetForegroundWindow returns 0 when no window is active, e.g. on the
        # lock screen — that is not evidence the app lost the user's attention.
        assert is_app_foreground(query=lambda: 0, self_pid=4242) is None
