"""The checks a plugin goes through (tools/market.py). The rights' lines are the same cases as the app's own test
(RCode tests/unit/test_plugin.c): the two have to agree."""
import hashlib, io, json, os, sys, tempfile, unittest, zipfile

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

    def test_program(self):
        """the app's own test_program (RCode tests/unit/test_plugin.c)"""
        runs = {"command": "python3", "args": ["${pluginDir}/main.py"]}
        self.assertEqual(M.look(plugin(None, program=runs))["rights"], ["run\tpython3 ./main.py"])
        e = M.look(plugin({"commands": [{"id": "add", "title": {"en-US": "Add", "zh-CN": "加"}, "icon": "plus", "menu": True, "palette": False}],
                           "panels": [{"id": "list", "title": "List"}, {"id": "set", "title": "Set", "place": "settings"}]},
                          program={**runs, "background": True, "uses": ["selection", "ai", "ai"]}))
        self.assertEqual(e["rights"], ["run\tpython3 ./main.py", "background\t1", "uses\tai", "uses\tselection"])
        self.assertEqual(e["has"], {"commands": [{"en-US": "Add", "zh-CN": "加"}], "panels": [{"en-US": "List"}, {"en-US": "Set"}]})
        self.assertTrue(M.looked_at(e))
        self.refused(plugin({"commands": [{"id": "add", "title": "Add"}]}), "program")
        self.refused(plugin({"panels": [{"id": "list", "title": "List"}]}), "program")
        for o, word in (({"args": []}, "command"), ({**runs, "uses": ["camera"]}, "uses"), ({**runs, "cwd": "/"}, "program"), ({**runs, "env": {"A B": "x"}}, "env"), ([], "program")):
            self.refused(plugin({}, program=o), word)
        self.refused(plugin({"commands": [{"id": "a"}]}, program=runs), "title")
        for key, o in (("commands", {"id": "a b", "title": "A"}), ("commands", {"id": "a", "title": "A", "menu": 1}), ("commands", {"id": "a", "title": "A", "when": "x"}),
                       ("panels", {"id": "a", "title": "A", "place": "sky"}), ("panels", {"id": "a", "title": "A", "icon": "../x"})):
            self.refused(plugin({key: [o]}, program=runs), key)
        self.refused(plugin({"commands": [{"id": "a", "title": "A"}, {"id": "a", "title": "B"}]}, program=runs), "commands")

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

    def zipped(self, entries):
        """entries: (name, bytes) or (ZipInfo, bytes)"""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in entries:
                z.writestr(name, data)
        return out.getvalue()

    def test_from_zip(self):
        files = plugin({"themes": ["a.json"]}, {"a.json": THEME, "bin/run": (True, b"x")})
        self.assertEqual(M.from_zip(M.package(files)), files)
        link = zipfile.ZipInfo("bin/run")
        link.create_system, link.external_attr = 3, 0o120777 << 16
        for bad in (b"", b"PK\3\4 not one", self.zipped([(link, b"/etc/passwd")]), M.package(files)[:-30], M.package(files).replace(b"#EEEEEE", b"#EEEEEF")):
            with self.assertRaises(M.Bad):
                M.from_zip(bad)
        with self.assertWarns(UserWarning):
            twice = self.zipped([("a", b"1"), ("a", b"2")])
        with self.assertRaises(M.Bad):
            M.from_zip(twice)
        with self.assertRaises(M.Bad):
            M.look(M.from_zip(self.zipped([(M.FILE, files[M.FILE][1]), ("../a", b"")])))
        room, M.PACKED_MAX = M.PACKED_MAX, 1000
        try:
            with self.assertRaises(M.Bad):   # small as a .zip, not in it
                M.from_zip(self.zipped([("a", b"0" * 1001)]))
        finally:
            M.PACKED_MAX = room

    def test_from_release(self):
        """a program of RCode's own: those bytes, asked for once"""
        data = self.zipped([(M.FILE, plugin(None, id="rcode/box", program={"command": "${pluginDir}/bin/box"})[M.FILE][1]), ("bin/box", b"\0" * (M.BYTES_MAX + 1))])
        url, asked = "https://github.com/rayelzz/RCode/releases/download/box-v1.0.0/box.zip", []

        def opened(request, timeout):
            asked.append(request.full_url)
            return io.BytesIO(data)

        for bad in ("https://github.com/acme/RCode/releases/download/v1/a.zip", "http://github.com/rayelzz/RCode/releases/download/v1/a.zip", url + "\n", url.replace("box.zip", "a/../../b.zip")):
            with self.assertRaises(M.Bad, msg=bad):
                M.from_release(bad, "0" * 64)
        with tempfile.TemporaryDirectory() as d:
            (root, M.ROOT), (was, M.urllib.request.urlopen) = (M.ROOT, os.path.join(d, "root")), (M.urllib.request.urlopen, opened)
            try:
                write(f"{M.ROOT}/plugins/rcode/box.json", {"package": url, "sha256": "0" * 64})
                with self.assertRaises(M.Bad):
                    M.build(f"{d}/none", f"{d}/0")
                write(f"{M.ROOT}/plugins/rcode/box.json", {"package": url, "sha256": hashlib.sha256(data).hexdigest()})
                M.build(f"{d}/none", f"{d}/1")
                M.build(f"{d}/1", f"{d}/2")
                e = read(f"{d}/2/index.json")["plugins"][0]
                self.assertEqual((e["id"], e["size"], e["rights"], len(asked)), ("rcode/box", len(data), ["run\t./bin/box"], 2))
                with open(f"{d}/2/{e['url'].removeprefix(M.BASE)}", "rb") as f:
                    self.assertEqual(f.read(), data)
                os.rename(f"{M.ROOT}/plugins/rcode", f"{M.ROOT}/plugins/acme")
                with self.assertRaises(M.Bad):   # nobody else's
                    M.build(f"{d}/none", f"{d}/3")
            finally:
                M.ROOT, M.urllib.request.urlopen = root, was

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
