import tempfile
import unittest
from pathlib import Path
from workspace import Workspace, WorkspaceError
from multi_agent_assistant import MultiAgentFileAssistant
from file_search_agent import FileSearchAgent
from file_summarizer_agent import FileSummarizerAgent

class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"workspace";self.root.mkdir()
        (self.root/"budget.txt").write_text("The budget deadline is March 18. The allocation is 12000.")
        (self.root/"support.md").write_text("The response time is two days.")
        (self.root/"sub").mkdir();(self.root/"sub"/"meeting.txt").write_text("The meeting starts at noon.")
        self.ws=Workspace(self.root);self.a=MultiAgentFileAssistant(self.ws)

    def tearDown(self): self.tmp.cleanup()

    def test_search_rank_and_citation(self):
        r=self.a.ask("budget deadline")
        self.assertEqual(r.sources[0],"budget.txt");self.assertIn("March 18",r.answer);self.assertEqual(r.status,"ok")

    def test_topic_expansion_music(self):
        (self.root/"jazz.txt").write_text("A pianist plays jazz.")
        r=self.a.ask("music")
        self.assertIn("jazz.txt",r.sources)

    def test_topic_expansion_finance(self):
        (self.root/"investing.txt").write_text("The subject is investment and debt.")
        r=self.a.ask("finance")
        self.assertIn("investing.txt",r.sources)

    def test_no_match(self):
        r=self.a.ask("Neptune spacecraft orbit")
        self.assertEqual(r.status,"no_match");self.assertEqual(r.sources,[])

    def test_nested_directory(self):
        r=self.a.ask("meeting starts",directory="sub")
        self.assertEqual(r.sources,["sub/meeting.txt"])

    def test_missing_dir(self):
        r=self.a.ask("budget",directory="missing")
        self.assertEqual(r.error_code,"MISSING_DIRECTORY")

    def test_missing_file(self):
        self.assertEqual(self.a.summarize("missing.txt").error_code,"MISSING_FILE")

    def test_traversal(self):
        self.assertEqual(self.a.summarize("../secret.txt").error_code,"OUTSIDE_WORKSPACE")

    def test_absolute_path(self):
        self.assertEqual(self.a.summarize(str(self.root/"budget.txt")).error_code,"OUTSIDE_WORKSPACE")

    def test_symlink(self):
        target=Path(self.tmp.name)/"secret.txt";target.write_text("secret")
        (self.root/"link.txt").symlink_to(target)
        self.assertNotIn("link.txt",self.ws.list_files())
        self.assertEqual(self.a.summarize("link.txt").error_code,"OUTSIDE_WORKSPACE")

    def test_inside_symlink_denied(self):
        (self.root/"alias.txt").symlink_to(self.root/"budget.txt")
        self.assertEqual(self.a.summarize("alias.txt").error_code,"SYMLINK_DENIED")

    def test_max_file_count(self):
        tiny=Workspace(self.root,max_files=1)
        with self.assertRaises(WorkspaceError) as e: tiny.list_files()
        self.assertEqual(e.exception.code,"FILE_LIMIT")

    def test_binary_rejected(self):
        (self.root/"binary.txt").write_bytes(b"hello\x00world")
        self.assertEqual(self.a.summarize("binary.txt").error_code,"UNSUPPORTED_FILE")

    def test_hidden_path(self):
        (self.root/".env").write_text("secret")
        self.assertNotIn(".env",self.ws.list_files())
        self.assertEqual(self.a.summarize(".env").error_code,"OUTSIDE_WORKSPACE")

    def test_unsupported(self):
        (self.root/"file.pdf").write_bytes(b"PDF")
        self.assertEqual(self.a.summarize("file.pdf").error_code,"UNSUPPORTED_FILE")

    def test_invalid_encoding(self):
        (self.root/"broken.txt").write_bytes(b"\xff")
        self.assertEqual(self.a.summarize("broken.txt").error_code,"DECODE_ERROR")
        answer=self.a.ask("budget")
        self.assertEqual(answer.status,"partial")
        self.assertEqual(answer.skipped["DECODE_ERROR"],1)

    def test_file_limit(self):
        tiny=Workspace(self.root,max_bytes=10)
        with self.assertRaises(WorkspaceError) as e: tiny.read("budget.txt")
        self.assertEqual(e.exception.code,"FILE_LIMIT")

    def test_invalid_query(self):
        self.assertEqual(self.a.ask("the and").error_code,"INVALID_QUERY")

    def test_report_no_overwrite(self):
        r=self.a.ask("budget",report="summary.md")
        self.assertEqual(r.status,"ok");self.assertIn("March 18",(self.root/"summary.md").read_text())
        self.assertEqual(self.a.ask("budget",report="summary.md").error_code,"EXISTS")

    def test_summary_is_extractive(self):
        doc=self.ws.read("budget.txt")
        s=FileSummarizerAgent(self.ws).summarize("budget.txt","deadline")
        self.assertTrue(all(e in doc.text for e in s.excerpts))

    def test_logs_do_not_include_raw_content_or_query(self):
        with self.assertLogs("file_assistant",level="INFO") as logs:
            a=self.a.ask("budget deadline unique_secret_input")
        log="\n".join(logs.output)
        self.assertNotIn("unique_secret_input",log)
        self.assertNotIn("March 18",log)
        self.assertIn("event=start",log);self.assertIn("event=end",log)

if __name__=="__main__":
    unittest.main()
