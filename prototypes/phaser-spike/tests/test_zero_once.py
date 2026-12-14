import unittest
from unittest.mock import Mock

from server.zero_once import run_once


class OfflineHost(unittest.TestCase):
    def test_one_decision(self):
        for choice, status in [
            ({"op": "wait"}, "wait"),
            ({"op": "edit", "kind": "灯", "cells": [[10, 10]], "r": 0}, "committed"),
            ({"op": "edit", "kind": "灯", "cells": [[-1, 0]], "r": 0}, "preview_rejected"),
            ({"op": "edit", "grant": {}}, "invalid"),
        ]:
            with self.subTest(status=status):
                decide = Mock(return_value=choice)
                result = run_once(decide)
                decide.assert_called_once()
                self.assertEqual(decide.call_args.args[0]["map"], "town")
                self.assertEqual(result["status"], status)
                self.assertEqual(result["changed"], status == "committed")
                self.assertTrue(result["restart_verified"])
