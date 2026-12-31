from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO

import structlog

from backup.json_logging import configure_logging


def test_logs_follow_a_replaced_stdout():
    with redirect_stdout(StringIO()):
        configure_logging()

    with redirect_stdout(StringIO()) as output:
        structlog.get_logger().info("later")

    assert '"event": "later"' in output.getvalue()
