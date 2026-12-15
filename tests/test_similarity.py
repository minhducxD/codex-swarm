"""Offline advisory matching on in-memory boards."""

import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch


SCRIPT = Path(os.getenv("SWARM_TEST_SCRIPT", Path(__file__).resolve().parents[1] /
                        "swarm/scripts/board.py")).with_name("work_claims.py")
SPEC = importlib.util.spec_from_file_location("work_claims", SCRIPT)
claims = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(claims)

LIST = "List viewer questions from video X"
ASK = "Which questions did people ask under video X?"


class SimilarityTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE tasks(name TEXT PRIMARY KEY, brief TEXT, "
                        "writes TEXT, state TEXT)")
        claims.ensure_schema(self.db)

    def add(self, name, brief, writes=(), state="queued"):
        self.db.execute("INSERT INTO tasks(name, brief, writes, state, scope, brief_key) "
                        "VALUES(?,?,?,?,?,?)", (name, brief, json.dumps(writes), state,
                                                name, claims.brief_key(brief, writes)))

    def test_paraphrase_across_scopes_is_evidence_only(self):
        self.add("comments", LIST, state="closed")
        self.assertIsNone(claims.matching_job(self.db, "ultra", "audience",
                                              claims.brief_key(ASK, [])))
        self.add("audience", ASK)
        self.db.execute("PRAGMA query_only=ON")
        hit, = claims.similar_jobs(self.db, ASK, [], current="audience")
        self.assertEqual((hit["owner"], hit["brief"], hit["state"], hit["scope"]),
                         ("comments", LIST, "closed", "comments"))
        self.assertEqual(hit["evidence"]["shared_terms"], ["question", "video", "viewer", "x"])
        self.assertEqual(json.loads(json.dumps(hit)), hit)
        self.assertEqual(claims.matching_job(self.db, "ultra", "comments",
                                            claims.brief_key("Other", []))["match"], "scope")

    def test_vietnamese_and_other_phrasings(self):
        self.add("vi", "Liệt kê các câu hỏi của khán giả trong video X")
        self.add("channels", "Find comparable creators on YouTube")
        self.add("market", "Review market size in Australia")
        for prompt, owner in [
            ("Người xem đã hỏi gì dưới video X?", "vi"),
            (ASK, "vi"),
            ("What do viewers want to know in comments on video X?", "vi"),
            ("Identify similar creators on YT", "channels"),
            ("Check the size of the market in Australia", "market"),
        ]:
            with self.subTest(prompt=prompt):
                hit, = claims.similar_jobs(self.db, prompt, [])
                self.assertEqual(hit["owner"], owner)

    def test_distinct_qualifiers_in_long_shared_template(self):
        text = LIST + " about pricing on TikTok in Q1 2026 before launch"
        self.add("research", text)
        for old, new in [
            ("X", "Y"), ("pricing", "delivery"), ("TikTok", "YouTube"),
            ("Q1", "Q2"), ("2026", "2025"), ("before", "after"),
            ("questions", "complaints"), ("List", "Review"), ("pricing", "not pricing"),
        ]:
            with self.subTest(new=new):
                self.assertEqual(claims.similar_jobs(self.db, text.replace(old, new), []), [])

    def test_case_sensitive_video_id(self):
        self.add("reader", LIST + " https://example.invalid/watch?v=ABC")
        self.assertFalse(claims.similar_jobs(self.db, ASK + " https://example.invalid/watch?v=abc", []))

    def test_crowded_bucket_keeps_better_and_path_compatible_matches(self):
        for i in range(80):
            self.add(str(i), LIST, [f"src/{i}"])
        self.add("best", ASK, ["lib"])
        for paths in ([], [Path("lib/a")]):
            hit, = claims.similar_jobs(self.db, ASK, paths, limit=1)
            self.assertEqual(hit["owner"], "best")

    def test_write_paths_qualify_but_do_not_create_similarity(self):
        self.add("editor", LIST, [r"Src\App"])
        self.assertFalse(claims.similar_jobs(self.db, ASK, [Path("src/apple")]))
        self.assertFalse(claims.similar_jobs(self.db, "Fix rendering", [Path("src/app")]))
        for target in ("src", "src/app", "src/app/widget.py"):
            hit, = claims.similar_jobs(self.db, ASK, iter([Path(target)]))
            self.assertTrue(hit["evidence"]["overlapping_writes"])

    def test_deterministic_rank_and_limit(self):
        for i, state in enumerate(("queued", "reserved", "reported", "closed")):
            self.add(str(i), LIST if i == 0 else ASK, state=state)
        for limit, owners in [(0, []), (1, ["1"]), (3, ["1", "2", "3"]),
                              (9, ["1", "2", "3", "0"])]:
            hits = claims.similar_jobs(self.db, ASK, [], limit=limit)
            self.assertEqual([hit["owner"] for hit in hits], owners)
        self.assertFalse(claims.similar_jobs(self.db, "  ? ", []))

    def test_wave_sees_prior_work_only_and_does_not_cache_on_rollback(self):
        self.add("previous", LIST)
        self.db.commit()
        self.add("first", ASK)
        self.add("second", LIST)
        self.add("third", "Review video Z")
        results = claims.similar_jobs_batch(self.db, [
            ("first", ASK, []), ("second", LIST, []), ("third", "Review video Z", [])
        ])
        self.assertEqual({name: [hit["owner"] for hit in hits] for name, hits in results.items()},
                         {"first": ["previous"], "second": ["previous", "first"], "third": []})
        self.db.rollback()
        self.assertEqual(len(claims.similar_jobs(self.db, ASK, [])), 1)

    def test_large_wave_one_scan_and_bounded_candidate_work(self):
        jobs = [(str(i), LIST if i % 2 else ASK, []) for i in range(1000)]
        for job in jobs:
            self.add(*job)
        sql, sizes = [], []
        rank = claims._rank

        def observe(candidates, *args):
            sizes.append(len(candidates))
            return rank(candidates, *args)

        self.db.set_trace_callback(sql.append)
        with patch.object(claims, "_rank", observe):
            hits = claims.similar_jobs_batch(self.db, jobs)
        self.assertEqual(len([s for s in sql if "FROM tasks" in s]), 1)
        self.assertLessEqual(max(sizes), 64)
        self.assertEqual(len(hits["999"]), 3)
        self.assertFalse(hits["0"])

    def test_legacy_query_needs_no_migration(self):
        self.db.execute("DROP TABLE tasks")
        self.db.execute("CREATE TABLE tasks(name, brief, writes, state)")
        self.db.execute("INSERT INTO tasks VALUES('old', ?, '[]', 'closed')", (LIST,))
        self.db.execute("PRAGMA query_only=ON")
        hit, = claims.similar_jobs(self.db, ASK, [])
        self.assertEqual(hit["owner"], "old")
        self.assertIsNone(hit["scope"])


if __name__ == "__main__":
    unittest.main()
