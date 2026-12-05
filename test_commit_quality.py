import subprocess
import tempfile
import unittest
from pathlib import Path

from commit_quality import score_commit


class CommitQualityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test User")
        self.git("config", "user.email", "test@example.com")
        (self.repo / "app.py").write_text("def greet():\n    return 'hello'\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "Add greeting function")

    def tearDown(self):
        self.temp_dir.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def test_scores_descriptive_commit_with_code_change(self):
        with (self.repo / "app.py").open("a") as source:
            source.write("\n\ndef farewell():\n    return 'goodbye'\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "Add farewell function")

        result = score_commit(self.repo, "HEAD")

        self.assertEqual(result["scores"]["relevance"], 100)
        self.assertEqual(result["scores"]["substantive_changes"], 100)
        self.assertFalse(result["junk"])

    def test_comment_only_commit_is_junk(self):
        with (self.repo / "app.py").open("a") as source:
            source.write("\n# Explain the greeting function\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "Document greeting function")

        result = score_commit(self.repo, "HEAD")

        self.assertEqual(result["scores"]["substantive_changes"], 0)
        self.assertTrue(result["junk"])

    def test_deleting_comment_only_file_is_junk(self):
        (self.repo / "comments.py").write_text("# temporary notes\n")
        self.git("add", "comments.py")
        self.git("commit", "-qm", "Add temporary notes")
        (self.repo / "comments.py").unlink()
        self.git("add", "-u")
        self.git("commit", "-qm", "Remove temporary notes")

        result = score_commit(self.repo, "HEAD")

        self.assertEqual(result["scores"]["substantive_changes"], 0)
        self.assertTrue(result["junk"])

    def test_vague_subject_scores_lower(self):
        (self.repo / "app.py").write_text("def greet():\n    return 'hi'\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "Update")

        result = score_commit(self.repo, "HEAD")

        self.assertLess(result["scores"]["descriptiveness"], 30)


if __name__ == "__main__":
    unittest.main()
