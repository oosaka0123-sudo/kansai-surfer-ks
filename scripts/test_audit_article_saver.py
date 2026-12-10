#!/usr/bin/env python3
import subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TODAY = r'''<?php
require_once __DIR__ . "/config.php";
$apiKey = "sk-ant-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA";
function save_article($articleData, $thumbPath = "") {
    $root = dirname(__DIR__);
    $list = json_decode(file_get_contents($root . "/blog/articles.json"), true);
    $slug = date("Y-m-d") . "-wave-today";
    $headers = ["x-api-key: " . $apiKey];
    $note = "今日の波はとても良いです";
    file_put_contents($root . "/blog/posts/" . $slug . ".php", $html);
    return $slug;
}
'''
POST = '''<?php
session_start();
if (!isset($_SESSION["admin"])) { exit; }
file_put_contents("../blog/articles.json", json_encode($list));
'''

class T(unittest.TestCase):
    def test_shape_only(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "auto_wave_today.php").write_text(TODAY, encoding="utf-8")
            Path(d, "save_post.php").write_text(POST, encoding="utf-8")
            out = subprocess.run([sys.executable, "-I", str(HERE / "audit_article_saver.py"), d],
                                 capture_output=True, text=True, check=True).stdout
        self.assertIn("SAVE_ARTICLE_FOUND=yes", out)
        self.assertIn('"/blog/articles.json"', out)
        self.assertIn('"/blog/posts/"', out)
        self.assertIn('"-wave-today"', out)
        self.assertNotIn("sk-ant", out)
        self.assertNotIn("x-api-key", out)
        self.assertNotIn("今日の波", out)
        self.assertNotIn("config.php", out)
        self.assertNotIn("session", out.lower())
        self.assertIn('save_post:4: file_put_contents("../blog/articles.json"', out)

if __name__ == "__main__":
    unittest.main(verbosity=2)
