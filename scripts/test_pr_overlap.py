from unittest import TestCase
from scripts.check_pr_overlap import analyze, safe_path

def node(n, filenames, truncated=False):
    return {"number": n, "files": {"nodes": [{"path": x} for x in filenames],
                                   "pageInfo": {"hasNextPage": truncated}}}

class OverlapTests(TestCase):
    def test_overlap_and_self_exclusion(self):
        repo={"pullRequest": node(3,["a.html","b.js"]),
              "pullRequests":{"nodes":[node(3,["a.html"]),node(4,["b.js","x"]),node(2,["a.html"])],
                              "pageInfo":{"hasNextPage":False}}}
        self.assertEqual(analyze(repo), ([(2,["a.html"]),(4,["b.js"])], False))

    def test_partial_and_no_overlap(self):
        repo={"pullRequest":node(3,["one"]), "pullRequests":{"nodes":[node(4,["two"],True)],
                "pageInfo":{"hasNextPage":False}}}
        self.assertEqual(analyze(repo),([],True))
        repo["pullRequests"]["nodes"][0]["files"]["pageInfo"]["hasNextPage"]=False
        self.assertEqual(analyze(repo),([],False))

    def test_path_annotations_safe(self):
        self.assertNotIn("\n", safe_path("a\n::warning::bad"))
        self.assertNotIn("%", safe_path("x%0A"))
