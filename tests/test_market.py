"""The checks a plugin goes through (tools/market.py). The rights' lines are the same cases as the app's own test
(RCode tests/unit/test_plugin.c): the two have to agree."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import market as M

THEME = {"id": "one-dark", "name": "One", "dark": True, "frame": "#101010", "card": "#202020", "text": "#EEEEEE", "accent": "#3388FF"}


def plugin(contributes, files=None, **more):
    o = {"schema": 1, "id": "acme/one", "version": "1.2.0", "name": "One", "description": "D", "license": "MIT", "contributes": contributes, **more}
    all_ = {M.FILE: (False, json.dumps(o).encode())}
    for k, v in (files or {}).items():
        all_[k] = v if isinstance(v, tuple) else (False, v if isinstance(v, bytes) else json.dumps(v).encode())
    return all_


def read(path):
    with open(path, "rb") as f:
        return json.loads(f.read())


def write(path, v):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(v, f)


SKILL = b"---\nname: review\ndescription: Reviews.\n---\nDo it.\n"


class Checks(unittest.TestCase):
    def refused(self, files, word=""):
        with self.assertRaises(M.Bad) as e:
            M.look(files)
        self.assertIn(word, str(e.exception))

    def rights(self, servers):
        return M.look(plugin({"mcpServers": servers}))["rights"]

    def test_parts(self):
        for s in ("acme/one", "a-1/b-2-c"):
            self.assertTrue(M.id_ok(s), s)
        for s in (None, "", "one", "/one", "acme/", "a/b/c", "Acme/one", "acme/-one", "acme/one-", "acme/o--e", "../one", "acme/o.e", "acme/one\n"):
            self.assertFalse(M.id_ok(s), s)
        for s in ("themes/a.json", "a", "主题/a.json", "console.json", "com.json", "a..json"):
            self.assertTrue(M.path_ok(s), s)
        for s in ("", "/a", "a/", "a//b", "../a", "a/../b", "./a", ".git/config", "a\\b", "c:/a", "a.", "a /b", "a\nb", "con", "themes/NUL.json", "com1.txt", 3):
            self.assertFalse(M.path_ok(s), s)
        for s in ("1", "1.0", "01.0.0", "1.0.0+b", "v1.0.0", "1.0.0-", "1.0.0\n"):
            self.assertFalse(M.version_ok(s), s)
        order = ["0.9.0", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc", "1.0.0", "1.0.1", "1.2.0", "1.10.0"]
        self.assertEqual(sorted(reversed(order), key=M.version_key), order)

    def test_looks(self):
        e = M.look(plugin({"themes": ["themes/a.json"]}, {"themes/a.json": THEME}))
        self.assertEqual((e["rights"], e["has"], e["colors"], e["themeIds"]), ([], {"themes": ["One"]}, ["#101010", "#3388FF", "#EEEEEE"], ["one-dark"]))
        self.assertFalse(M.looked_at(e))
        self.assertTrue(M.looked_at(M.look(plugin({"languages": ["a.json"]}, {"a.json": {"tag": "ja-JP", "name": "日本語", "messages": {"a": "b"}}}))))
        self.refused(plugin({"themes": ["a.json"]}), "a.json")
        self.refused(plugin({"themes": ["a.json"]}, {"a.json": {**THEME, "frame": "red"}}), "frame")
        self.refused(plugin({"themes": ["a.json"]}, {"a.json": b"{"}), "JSON")
        self.refused(plugin({"hooks": ["x"]}), "contributes")
        self.refused(plugin({}), "nothing")
        self.refused(plugin({"themes": []}, None, homepage="javascript:x"), "homepage")
        self.refused({M.FILE: (False, b'{"schema":1,"schema":1}')}, "twice")
        self.refused(plugin({"themes": ["a.json"]}, {"a.json": THEME, "A.json": THEME}), "case")
        self.refused({}, M.FILE)

    def test_rights(self):
        e = M.look(plugin({"skills": ["skills/review"]}, {"skills/review/SKILL.md": SKILL, "skills/review/a.py": b"", "skills/review/run": (True, b""), "skills/review/b.md": b""}))
        self.assertEqual(e["rights"], ["skill\treview", "script\t2"])
        self.assertTrue(M.looked_at(e))
        self.assertEqual(self.rights([{"name": "n", "command": "node", "args": ["${pluginDir}/s.js", "a b", "", 'say "x"'], "env": {"NODE_OPTIONS": "--require x", "K": "v"}}]),
                         ['run\t"NODE_OPTIONS=--require x" K=v node ./s.js "a b" "" "say \\"x\\""'])
        self.assertEqual(self.rights([{"name": "n", "command": "node", "args": ["a\u202eb\nc", "\u200b"]}]), ['run\tnode "a?b c" ?'])
        self.assertEqual(self.rights([{"name": "n", "url": "https://mcp.example.com:8443/x?y"}, {"name": "m", "url": "http://localhost:3000/mcp"}]),
                         ["net\tmcp.example.com:8443", "net\tlocalhost:3000"])
        for bad in ("http://example.com/", "http://127.0.0.1.evil.com/", "http://localhost:80@evil.com/", "https://good.com\\@evil.com/", "ftp://x/", "https:///x", ""):
            with self.assertRaises(M.Bad, msg=bad):
                self.rights([{"name": "n", "url": bad}])
        for bad in ([{"name": "rcode", "command": "x"}], [{"name": "n", "command": "x"}, {"name": "n", "command": "y"}], [{"name": "n", "command": "x", "cwd": "/"}], [{"name": "n"}], {}):
            with self.assertRaises(M.Bad, msg=bad):
                self.rights(bad)
        self.refused(plugin({"skills": ["skills/review"]}, {"skills/review/SKILL.md": b"no header"}), "SKILL.md")

    def test_address(self):
        for s in ("http://github.com/a/b", "https://github.com/a", "https://github.com/-a/b", "https://evil.com/a/b", "https://github.com/a/b/tree/-x", "https://github.com/a/b/issues/3",
                  "https://github.com/a/b/tree/main/../..", "https://github.com/a/$(x)", "https://github.com/a/b --upload-pack=x"):
            with self.assertRaises(M.Bad, msg=s):
                M.resolve(s)

    def test_package(self):
        files = plugin({"themes": ["a.json"]}, {"a.json": THEME, "run.sh": (True, b"x")})
        self.assertEqual(M.package(files), M.package(dict(reversed(files.items()))))
        self.assertNotIn("--", json.dumps({"path": "a--b"}).replace("--", "-\\u002d"))
        self.assertEqual(json.loads(json.dumps({"path": "a--b"}).replace("--", "-\\u002d")), {"path": "a--b"})

    def test_shown(self):
        self.assertEqual(M.shown("a\n```\n@x\u202e"), "    a\n    ```\n    @x?")

    def test_build(self):
        """the marketplace as it is: every plugin kept here is good, and made twice it is the same"""
        with tempfile.TemporaryDirectory() as d:
            root, M.ROOT = M.ROOT, os.path.join(d, "root")
            try:
                for f, v in {"plugins/rcode/a.json": {"folder": "official/a"}, "official/a/rcode-plugin.json": json.loads(plugin({"themes": ["t.json"]}, id="rcode/a")[M.FILE][1]), "official/a/t.json": THEME}.items():
                    write(f"{M.ROOT}/{f}", v)
                M.build(f"{d}/none", f"{d}/1")
                M.build(f"{d}/1", f"{d}/2")
                one, two = (read(f"{d}/{k}/index.json") for k in "12")
                self.assertEqual(one, two)
                e = one["plugins"][0]
                self.assertTrue(e["official"] and os.path.exists(f"{d}/2/{e['url'].removeprefix(M.BASE)}"))
                write(f"{M.ROOT}/official/a/t.json", {**THEME, "name": "Two"})
                with self.assertRaises(M.Bad):   # changed under the same version
                    M.build(f"{d}/2", f"{d}/3")
                write(f"{M.ROOT}/official/a/rcode-plugin.json", json.loads(plugin({"themes": ["t.json"]}, id="rcode/a", version="1.3.0")[M.FILE][1]))
                M.build(f"{d}/2", f"{d}/4")
                self.assertEqual(len(os.listdir(f"{d}/4/packages")), 2)   # the version before for one more
                self.assertGreater(read(f"{d}/4/index.json")["serial"], two["serial"])
                write(f"{M.ROOT}/plugins/rcode/a.json", {"repo": "acme/one", "commit": "0" * 40})
                with self.assertRaises(M.Bad):
                    M.build(f"{d}/none", f"{d}/5")
            finally:
                M.ROOT = root


if __name__ == "__main__":
    unittest.main()
