import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import automation
from ai_engine import AIEngine
from memory import MemoryManager
from monitor import get_metrics
from permissions import PermissionManager, is_safe_path

class TestAANAUpgrade(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.gettempdir()) / "test_aana_mem.json"
        if tmp.exists():
            tmp.unlink()
        self.ai = AIEngine(MemoryManager(path=tmp), PermissionManager())

    def test_existing_open_notepad(self):
        calls = []
        tools = {"open_app": lambda a: (calls.append(a), f"Opening {a.capitalize()}.")[1]}
        self.assertEqual(self.ai.process("A.A.N.A, open Notepad", tools), "Opening Notepad.")
        self.assertEqual(calls, ["notepad"])

    def test_personality(self):
        self.assertEqual(self.ai.process("Hey A.A.N.A", {}), "Hello! All systems are online.")
        self.assertIn("manage applications", self.ai.process("What can you do?", {}))

    def test_safety_and_metrics(self):
        self.assertFalse(is_safe_path(Path("C:/Windows/System32/cmd.exe")))
        self.assertIn("not in the approved", automation.open_app("evil_unknown_tool"))
        self.assertIn("cpu", get_metrics(False))

    @patch.object(AIEngine, "_ask_gemini")
    def test_gemini_mock(self, mock_g):
        mock_g.return_value = {"tool": "none", "arg": "", "reply": "All systems ready."}
        self.assertEqual(self.ai.process("Explain recursion", {}), "All systems ready.")

if __name__ == "__main__":
    unittest.main()
