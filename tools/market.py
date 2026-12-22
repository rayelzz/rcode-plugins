#!/usr/bin/env python3
"""RCode's plugin marketplace: checks plugins, packs them and makes the index the app reads. Standard library only.

    market.py check <folder or .zip>    is this a plugin the marketplace would take, and what could it do
    market.py build <old> <out>         packages and index.json in <out>; <old> is the marketplace as it is now
    market.py submit                    in a workflow: an issue that gives a plugin's address, or "/approve <commit>"

A plugin's files are only read, never run. What a plugin can do is worked out from its files the way the app does it
(RCode src/core/plugin/plugdef.c): the app refuses a package that can do more than the index says."""
import datetime, hashlib, io, json, os, re, stat, subprocess, sys, tempfile, time, urllib.request, zipfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "rayelzz/rcode-plugins"
BASE = f"https://raw.githubusercontent.com/{REPO}/market/"
FILE = "rcode-plugin.json"
KINDS = ("themes", "syntaxes", "languages", "skills")
PLATFORMS = ("macos", "windows", "linux")
FILES_MAX, BYTES_MAX, JSON_MAX, LANGUAGE_MAX, INDEX_MAX, OFFERS_MAX = 500, 8 << 20, 64 << 10, 512 << 10, 1 << 20, 1000
PACKED_MAX = 32 << 20   # a package made elsewhere (RCode's own programs), and what is in it; the app takes no larger one
ITEMS_MAX, SERVERS_MAX, PATH_MAX, TEXT_MAX = 16, 8, 200, 600
COMMANDS_MAX, PANELS_MAX = 32, 8
USES = ("ai", "providers", "selection")
ME = "github-actions[bot]"


class Bad(Exception):
    """what is wrong with a plugin, for its author"""


# ---- the parts of a description ----

WORD = r"[a-z0-9]+(?:-[a-z0-9]+)*"
NUMBER = r"(?:0|[1-9][0-9]{0,8})"
VERSION = re.compile(rf"({NUMBER})\.({NUMBER})\.({NUMBER})(?:-((?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?")
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)", re.I)
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
RUNNABLE = (".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".ts", ".rb", ".pl", ".ps1", ".bat", ".cmd", ".exe")


def full(pattern, s):
    return isinstance(s, str) and re.fullmatch(pattern, s) is not None


def id_ok(s):
    if not full(rf"{WORD}/{WORD}", s):
        return False
    owner, name = s.split("/")
    return len(owner) <= 39 and len(name) <= 56


def path_ok(s):
    """stays inside the plugin and works on every system"""
    if not isinstance(s, str) or not s or len(s.encode("utf-8", "surrogatepass")) > PATH_MAX or re.search(r'[\x00-\x1f\x7f\\:*?"<>|\ud800-\udfff]', s):
        return False
    return all(p and p[0] != "." and p[-1] not in ". " and not RESERVED.match(p) for p in s.split("/"))


def version_ok(s):
    return isinstance(s, str) and len(s) <= 64 and VERSION.fullmatch(s) is not None


def version_key(s):
    m = VERSION.fullmatch(s)
    pre = m.group(4)
    # a release comes after its prereleases; numbers before words, compared as numbers
    parts = [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")] if pre else []
    return tuple(int(m.group(i)) for i in (1, 2, 3)), 0 if pre else 1, parts


def https_ok(s):
    return isinstance(s, str) and len(s) <= TEXT_MAX and full(r"https://[^\s\x00-\x20\x7f\"'<>\\`]+", s)


def once(pairs):
    """an object's keys, each once: readers do not agree on which of two counts"""
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f'"{k}" is there twice')
        d[k] = v
    return d


def read_json(data, name, limit):
    if len(data) > limit:
        raise Bad(f"{name}: larger than {limit >> 10} KB")
    try:
        def no(c):
            raise ValueError(f"{c} is not JSON")
        v = json.loads(data.decode("utf-8"), object_pairs_hook=once, parse_constant=no)
    except (ValueError, RecursionError) as e:
        raise Bad(f"{name}: not valid JSON ({e})")
    if not isinstance(v, dict):
        raise Bad(f"{name}: not a JSON object")
    return v


def line(s):
    """a text for a person: one line, at most TEXT_MAX bytes"""
    s = re.sub(r"[\x00-\x1f\x7f]", " ", s)
    return s.encode("utf-8", "replace")[:TEXT_MAX].decode("utf-8", "ignore")


def texts(v, key, needed=False):
    """a text, or one a language -> {"en-US": ...}"""
    if isinstance(v, str) and v:
        return {"en-US": line(v)}
    if isinstance(v, dict) and v and all(full(r"[A-Za-z0-9-]{2,15}", k) and isinstance(t, str) and t for k, t in v.items()) and len(v) <= 16:
        return {k: line(t) for k, t in v.items()}
    if v in (None, "") and not needed:
        return {}
    raise Bad(f'{FILE}: "{key}" has to be a text, or an object with one a language ({{"en-US": "...", "zh-CN": "..."}})')


# ---- what it can do ----

def word(w):
    """one word of a command line as it is shown: quotes when it would not read as one, nothing that hides or turns text"""
    quoted = not w or re.search(r"[ \t\r\n\"']", w)
    out = []
    for part in re.split(r"(\$\{pluginDir\})", w):
        if part == "${pluginDir}":
            out.append(".")
            continue
        part = re.sub(r"[\x00-\x1f\x7f]", " ", part)
        part = re.sub("[\u200b-\u200f\u2028-\u202e\u2060-\u206f]", "?", part)
        out.append(re.sub(r'(["\\])', r"\\\1", part) if quoted else part)
    s = "".join(out)
    return f'"{s}"' if quoted else s


def text(v):
    return isinstance(v, str) and "\0" not in v and len(v.encode()) <= 8 << 10


def pairs(o, key, who):
    m = o.get(key, {})
    if not isinstance(m, dict) or len(m) > 16 or not all(k and len(k) <= 128 and not re.search(r"[=:\x00-\x20\x7f]", k) and text(v) for k, v in m.items()):
        raise Bad(f'{FILE}: {who}: "{key}" has to be an object of texts, 16 at most')
    return m


def started(o, who):
    """a command line as it is shown: what it is started with too"""
    env, args = pairs(o, "env", who), o.get("args", [])
    if not text(o.get("command")) or not o["command"] or not isinstance(args, list) or len(args) > 16 or not all(text(a) for a in args):
        raise Bad(f'{FILE}: {who}: "command" is a text, "args" a list of texts, 16 at most')
    return "run\t" + " ".join(word(w) for w in [f"{k}={v}" for k, v in env.items()] + [o["command"]] + args)


def program(o):
    """the plugin's own program: its lines of what it can do"""
    if not isinstance(o, dict) or set(o) - {"command", "args", "env", "background", "uses"}:
        raise Bad(f'{FILE}: "program" holds command, args, env, background, uses')
    uses = o.get("uses", [])
    if not isinstance(o.get("background", False), bool) or not isinstance(uses, list) or not all(u in USES for u in uses):
        raise Bad(f'{FILE}: "program": "background" is true or false, "uses" a list of {", ".join(USES)}')
    return [started(o, '"program"')] + ["background\t1"] * o.get("background", False) + [f"uses\t{u}" for u in USES if u in uses]


def items(list_, key, limit, known):
    """commands or panels: their names"""
    if not isinstance(list_, list) or len(list_) > limit:
        raise Bad(f'{FILE}: "{key}" is a list, {limit} at most')
    ids, names = set(), []
    for o in list_:
        if not isinstance(o, dict) or not full(r"[A-Za-z0-9_-]{1,40}", o.get("id")) or o["id"] in ids:
            raise Bad(f'{FILE}: each of "{key}" needs an "id" of its own: letters, digits, "-" and "_", 40 at most')
        if set(o) - {"id", "title", "icon"} - known:
            raise Bad(f'{FILE}: "{key}", "{o["id"]}": unknown {", ".join(sorted(set(o) - {"id", "title", "icon"} - known))}')
        if "icon" in o and (not full(WORD, o["icon"]) or len(o["icon"]) > 40):
            raise Bad(f'{FILE}: "{key}", "{o["id"]}": "icon" is one of the names in docs/icons.md')
        if any(not isinstance(o[k], bool) for k in known - {"place"} if k in o) or o.get("place", "tab") not in ("tab", "settings"):
            raise Bad(f'{FILE}: "{key}", "{o["id"]}": where it shows is true or false, "place" is "tab" or "settings"')
        ids.add(o["id"])
        names.append(texts(o.get("title"), "title", True))
    return names


def server(o):
    """an MCP server: its line of what it can do"""
    if not isinstance(o, dict) or not full(r"[A-Za-z0-9_-]{1,63}", o.get("name")) or o["name"] in ("rcode", "rcode_threads", "ycode"):
        raise Bad(f'{FILE}: a server in "mcpServers" needs a "name" of letters, digits, "-" and "_"')
    name = o["name"]
    known = {"name", "command", "args", "env"} if "command" in o else {"name", "url", "headers", "type", "transport"}
    if set(o) - known:
        raise Bad(f'{FILE}: server "{name}": unknown {", ".join(sorted(set(o) - known))}')
    if "command" in o:
        return started(o, f'server "{name}"')
    pairs(o, "headers", f'server "{name}"')
    url = o.get("url")
    m = re.fullmatch(r"(https?)://([\x21-\x7e]*?)(?:[/?#].*)?", url) if text(url) else None
    if not m or re.search(r"[\\ \"'<>`]", url) or "@" in m[2] or not re.fullmatch(r"[^:]+(?::\d+)?|\[[0-9a-fA-F:]+\](?::\d+)?", m[2]):
        raise Bad(f'{FILE}: server "{name}": "url" is not an address')
    if m[1] == "http" and m[2].split(":")[0] not in ("127.0.0.1", "localhost"):
        raise Bad(f'{FILE}: server "{name}": the address has to be https')
    return "net\t" + m[2]


# ---- a plugin's files ----

def theme(o, name):
    colors = lambda v, n, names: (isinstance(v, list) and len(v) == n and all(full(COLOR, c) for c in v)) or \
        (names is not None and isinstance(v, dict) and set(v) <= set(names) and all(full(COLOR, c) for c in v.values()))
    if not full(r"[a-z0-9]+(?:-[a-z0-9]+)*", o.get("id")) or len(o["id"]) > 40:
        raise Bad(f'{name}: "id" is lower-case letters, digits and "-"')
    for key in ("frame", "card", "popup", "text", "text_muted", "text_dim", "accent", "accent_fill", "selection", "error", "warning"):
        if key in o and not full(COLOR, o[key]):
            raise Bad(f'{name}: "{key}" is not a color (#RRGGBB)')
    syntax = ("text", "keyword", "builtin", "string", "number", "comment", "function", "decorator", "property")
    tokens = syntax + ("type", "escape", "variable", "tag", "attribute", "heading", "emphasis", "strong", "link", "inserted", "deleted", "warning")
    for key, n, names in (("gutter", 2, None), ("git", 4, ("modified", "added", "deleted", "conflict")), ("syntax", 9, syntax), ("ansi", 16, None), ("tokens", 0, tokens)):
        if key in o and not colors(o[key], n, names):
            raise Bad(f'{name}: "{key}" is not a list of colors (#RRGGBB) as the format has it')
    for key in ("frame", "card", "text", "accent"):
        if key not in o:
            raise Bad(f'{name}: "{key}" is missing')
    if not isinstance(o.get("dark"), bool) or not isinstance(o.get("name"), str) or not o["name"]:
        raise Bad(f'{name}: "name" and "dark" (true or false) are needed')
    return line(o["name"])


SYNTAX_KEYS = {"id", "name", "base", "merge", *"""
    apostrophes backslash_commands backtick_escapes backtick_string block_comments block_strings builtins capitalized_types
    code_escapes code_tokens colon_symbols comment_needs_space decorators diff_lines double_quote_string doubled_quotes escape_char
    extensions file_names hash_attributes hash_lines heredocs ignore_case indent_after indent_unit interpolation interpreters
    key_separators keywords line_comments line_start_comments line_string log_lines long_brackets macros multiline_strings name_chars
    name_prefixes name_sigils name_suffixes nested_comments prose_quotes quoted_identifiers quoted_keys raw_prefixes raw_strings
    regex_literals section_headers single_quote_escapes single_quote_string surround tag_indent template_interpolation triple_quotes
    variables
""".split()}


def syntax(o, name):
    if not full(r"[a-z0-9_-]{1,32}", o.get("id")):
        raise Bad(f'{name}: "id" is lower-case letters, digits, "-" and "_", 32 at most')
    if not (isinstance(o.get("name"), str) and o["name"]) and o.get("merge") is not True:
        raise Bad(f'{name}: "name" is needed')
    if set(o) - SYNTAX_KEYS:
        raise Bad(f'{name}: the app does not know {", ".join(sorted(set(o) - SYNTAX_KEYS))}')
    return line(o.get("name") or o["id"])


def language(o, name):
    if not full(r"[A-Za-z0-9-]{2,15}", o.get("tag")) or not isinstance(o.get("name"), str) or not o["name"]:
        raise Bad(f'{name}: "tag" ("ja-JP") and "name" are needed')
    m = o.get("messages")
    if not isinstance(m, dict) or not m or not all(isinstance(v, str) for v in m.values()):
        raise Bad(f'{name}: "messages" is an object of texts')
    return line(o["name"])


def look(files, limit=BYTES_MAX):
    """files: {path: (runnable, bytes)}. -> what the index says of it; Bad"""
    if FILE not in files:
        raise Bad(f"there is no {FILE}")
    if len(files) > FILES_MAX or sum(len(b) for _, b in files.values()) > limit:
        raise Bad(f"too large: {FILES_MAX} files and {limit >> 20} MB at most")
    seen = {}
    for p in files:
        if not path_ok(p):
            raise Bad(f"a file's name does not work on every system: {p!r}")
        if seen.setdefault(p.lower(), p) != p:
            raise Bad(f"two files differ only in case: {p!r}")
    o = read_json(files[FILE][1], FILE, JSON_MAX)
    if o.get("schema") != 1 or isinstance(o.get("schema"), bool):
        raise Bad(f'{FILE}: "schema" has to be 1')
    if not id_ok(o.get("id")):
        raise Bad(f'{FILE}: "id" has to be "owner/name", lower-case letters, digits and "-"')
    if not version_ok(o.get("version")):
        raise Bad(f'{FILE}: "version" has to be like 1.0.0')
    if "rcode" in o and not version_ok(o["rcode"]):
        raise Bad(f'{FILE}: "rcode" is the oldest RCode it works with, like 0.2.0')
    if "homepage" in o and not https_ok(o["homepage"]):
        raise Bad(f'{FILE}: "homepage" has to be an https address')
    p = o.get("platforms", [])
    if not isinstance(p, list) or not all(x in PLATFORMS for x in p):
        raise Bad(f'{FILE}: "platforms" is a list of {", ".join(PLATFORMS)}')
    for key in ("author", "license"):
        if key in o and not isinstance(o[key], str):
            raise Bad(f'{FILE}: "{key}" has to be a text')
    if not o.get("license"):
        raise Bad(f'{FILE}: "license" is needed, like "MIT"')
    entry = {"id": o["id"], "version": o["version"], "name": texts(o.get("name"), "name", True), "description": texts(o.get("description"), "description", True)}
    brings = o.get("contributes")
    if brings is None and "program" in o:
        brings = {}
    all_kinds = (*KINDS, "mcpServers", "commands", "panels")
    if not isinstance(brings, dict) or set(brings) - {*all_kinds}:
        raise Bad(f'{FILE}: "contributes" holds {", ".join(all_kinds)}')
    has, rights, scripts, ids, colors = {}, [], 0, [], None
    for kind, read, limit in (("themes", theme, JSON_MAX), ("syntaxes", syntax, 256 << 10), ("languages", language, LANGUAGE_MAX), ("skills", None, 0)):
        paths = brings.get(kind, [])
        if not isinstance(paths, list) or len(paths) > ITEMS_MAX or not all(path_ok(x) for x in paths) or len(set(paths)) != len(paths):
            raise Bad(f'{FILE}: "{kind}" is a list of paths inside the plugin, {ITEMS_MAX} at most')
        for path in paths:
            if read:
                if not path.endswith(".json") or path not in files:
                    raise Bad(f"{path}: not there, or not a .json file")
                v = read_json(files[path][1], path, limit)
                has.setdefault(kind, []).append(read(v, path))
                if kind == "themes":
                    ids.append(v["id"])
                    colors = colors or [v["frame"], v["accent"], v["text"]]
                continue
            md = files.get(f"{path}/SKILL.md")
            if not md:
                raise Bad(f"{path}/SKILL.md is not there")
            if not re.match(rb"---\r?\n(?:.*\r?\n)*?---\r?\n", md[1]) or b"\ndescription:" not in md[1].split(b"\n---", 1)[0]:
                raise Bad(f'{path}/SKILL.md has to start with "---" lines that hold a "name" and a "description"')
            name = path.rsplit("/", 1)[-1]
            has.setdefault(kind, []).append(name)
            rights.append(f"skill\t{name}")
            scripts += sum(1 for f, (runs, _) in files.items() if f.startswith(path + "/") and (runs or f.lower().endswith(RUNNABLE)))
    if scripts:
        rights.append(f"script\t{scripts}")
    servers = brings.get("mcpServers", [])
    if not isinstance(servers, list) or len(servers) > SERVERS_MAX:
        raise Bad(f'{FILE}: "mcpServers" is a list, {SERVERS_MAX} at most')
    for s in servers:
        rights.append(server(s))
        if s["name"] in has.get("mcpServers", []):
            raise Bad(f'{FILE}: two servers are named "{s["name"]}"')
        has.setdefault("mcpServers", []).append(s["name"])
    for key, limit, known in (("commands", COMMANDS_MAX, {"menu", "composer", "selection", "palette"}), ("panels", PANELS_MAX, {"place"})):
        names = items(brings.get(key, []), key, limit, known)
        if names:
            has[key] = names
    if "program" in o:
        rights += program(o["program"])
    elif "commands" in has or "panels" in has:
        raise Bad(f'{FILE}: commands and panels need a "program" that does what they say')
    if not has and "program" not in o:
        raise Bad(f'{FILE}: "contributes" has nothing in it')
    entry |= {"author": line(o.get("author") or o["id"].split("/")[0]), "license": line(o["license"]), "has": has, "rights": rights}
    for key in ("rcode", "homepage"):
        if key in o:
            entry[key] = o[key]
    if p:
        entry["platforms"] = p
    if colors:
        entry["colors"] = colors
    if ids:
        entry["themeIds"] = ids
    return entry


def looked_at(entry):
    """does a person look at it before it is listed: it gives agents instructions, runs or sends something, or puts words in
    the app's own mouth (a language: what its buttons say)"""
    return bool(entry["rights"]) or "languages" in entry["has"]


# ---- where the files come from ----

def from_folder(folder):
    files = {}
    for at, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d[0] != ".")
        for n in sorted(names):
            if n[0] == ".":
                continue
            full_path = os.path.join(at, n)
            rel = os.path.relpath(full_path, folder).replace(os.sep, "/")
            if os.path.islink(full_path) or not os.path.isfile(full_path):
                raise Bad(f"{rel}: links are not taken")
            with open(full_path, "rb") as f:
                files[rel] = (bool(os.stat(full_path).st_mode & 0o111), f.read(BYTES_MAX + 1))
        for d in dirs:
            if os.path.islink(os.path.join(at, d)):
                raise Bad(f"{d}: links are not taken")
        if len(files) > FILES_MAX:
            break
    return files


GIT = ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "core.hooksPath=/dev/null", "-c", "credential.helper="]
GIT_ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}


def git(*args, cwd=None, what="git"):
    try:
        r = subprocess.run([*GIT, *args], cwd=cwd, env=GIT_ENV, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        raise Bad(f"{what}: it took too long")
    if r.returncode:
        raise Bad(f"{what}: {r.stderr.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['failed']}")
    return r.stdout


ADDRESS = re.compile(r"https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9_][A-Za-z0-9._-]{0,99}?)(?:\.git)?(?:/tree/([A-Za-z0-9_][A-Za-z0-9._+-]{0,99})(?:/([^\s?#]+?))?)?/?")


def resolve(address):
    """a GitHub address -> (owner/repo, commit, path). The commit is what one of the repository's own branches or tags is at:
    GitHub also hands out a fork's commits under the address of the repository it was forked from"""
    m = ADDRESS.fullmatch(address.strip())
    if not m or (m[4] and not path_ok(m[4])):
        raise Bad("the address has to be https://github.com/<owner>/<repository>, with /tree/<branch or tag>/<folder> when it is not at the top")
    repo, ref, path = f"{m[1]}/{m[2]}", m[3], m[4] or ""
    url = f"https://github.com/{repo}"
    heads = {}
    for row in git("ls-remote", "--", url, what=url).decode("utf-8", "replace").splitlines():
        commit, _, name = row.partition("\t")
        if full(r"[0-9a-f]{40}", commit):
            heads[name] = commit
    names = [f"refs/tags/{ref}^{{}}", f"refs/tags/{ref}", f"refs/heads/{ref}"] if ref else ["HEAD"]
    commit = next((heads[n] for n in names if n in heads), None)
    if not commit:
        raise Bad(f"{url} has no branch or tag {ref}" if ref else f"{url} is empty")
    return repo, commit, path


def from_commit(repo, commit, path):
    """a folder of a repository at a commit, without a working copy: no filter, hook or link of its own does anything"""
    with tempfile.TemporaryDirectory() as d:
        git("init", "-q", "--bare", ".", cwd=d)
        git("fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", f"https://github.com/{repo}", commit, cwd=d, what=f"{repo} at {commit[:12]}")
        rows = git("ls-tree", "-r", "-l", "-z", commit, *(["--", f"{path}/"] if path else []), cwd=d).split(b"\0")
        files, total = {}, 0
        for row in rows:
            if not row:
                continue
            head, _, name = row.partition(b"\t")
            mode, _, blob, size = head.split()
            try:
                rel = name.decode("utf-8")
            except UnicodeDecodeError:
                raise Bad("a file's name is not UTF-8")
            rel = rel[len(path) + 1:] if path else rel
            if any(p.startswith(".") for p in rel.split("/")):
                continue   # .gitignore, .github: not the plugin's
            if mode not in (b"100644", b"100755"):
                raise Bad(f"{rel}: links and submodules are not taken")
            total += int(size)
            if len(files) >= FILES_MAX or total > BYTES_MAX:
                raise Bad(f"too large: {FILES_MAX} files and {BYTES_MAX >> 20} MB at most")
            files[rel] = (mode == b"100755", git("cat-file", "blob", blob.decode(), cwd=d))
        return files


def package(files):
    """the same files make the same bytes, whenever and wherever"""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted(files):
            runs, data = files[name]
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3   # (not compressed: a zlib's output is not every zlib's)
            info.external_attr = (0o100755 if runs else 0o100644) << 16
            z.writestr(info, data)
    return out.getvalue()


def from_zip(data):
    """the files of a package made elsewhere"""
    files, total = {}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                mode = info.external_attr >> 16
                if info.filename in files or info.flag_bits & 1 or (stat.S_IFMT(mode) and not stat.S_ISREG(mode)):
                    raise Bad(f"{line(info.filename)}: there twice, locked, or not an ordinary file")
                total += info.file_size
                if len(files) == FILES_MAX or total > PACKED_MAX:
                    raise Bad(f"too large: {FILES_MAX} files and {PACKED_MAX >> 20} MB at most")
                files[info.filename] = (bool(mode & 0o111), z.read(info))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, EOFError, zlib.error) as e:
        raise Bad(f"not a .zip that can be read: {e}")
    return files


def from_release(url, sha256):
    """RCode's own programs are built and signed where RCode is: the .zip of one of its releases, those bytes"""
    if not full(r"https://github\.com/rayelzz/RCode/releases/download/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\.zip", url) or not full(r"[0-9a-f]{64}", sha256):
        raise Bad('"package" is a .zip of a release of RCode, with its "sha256"')
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "rcode-plugins"}), timeout=60) as r:
        data = r.read(PACKED_MAX + 1)
    if len(data) > PACKED_MAX or hashlib.sha256(data).hexdigest() != sha256:
        raise Bad(f"{url} is not the file with that sha256")
    return data


# ---- the index ----

def listed():
    """plugins/<owner>/<name>.json, each: {"repo", "commit", "path"}; RCode's own also {"folder"}, kept here, or {"package", "sha256"}"""
    out = []
    top = os.path.join(ROOT, "plugins")
    for owner in sorted(os.listdir(top)):
        if not os.path.isdir(os.path.join(top, owner)):
            continue
        for name in sorted(os.listdir(os.path.join(top, owner))):
            if name.endswith(".json"):
                with open(os.path.join(top, owner, name), "rb") as f:
                    out.append((f"{owner}/{name[:-5]}", read_json(f.read(), name, JSON_MAX)))
    return out


def old_index(folder):
    try:
        with open(os.path.join(folder, "index.json"), "rb") as f:
            return json.loads(f.read())
    except FileNotFoundError:
        return {"serial": 0, "plugins": []}


def build(old, out):
    was = old_index(old)
    before = {e["id"]: e for e in was["plugins"]}
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    os.makedirs(f"{out}/packages", exist_ok=True)
    entries, themes, keep = [], {}, set()
    for id_, at in listed():
        prev = before.get(id_)
        source = {k: at[k] for k in ("repo", "commit", "path", "package", "sha256") if at.get(k)}
        if source and prev and prev.get("source") == source:   # packed before: those bytes, whatever became of its repository
            entry = prev
        else:
            data = None
            if ("folder" in at or "package" in at) and not id_.startswith("rcode/"):
                raise Bad(f"{id_}: only RCode's own are kept here")
            if "package" in at:
                data = from_release(at["package"], at.get("sha256"))
                files, home = from_zip(data), "https://github.com/rayelzz/RCode"
            elif "folder" in at:
                if not full(rf"official/{WORD}", at["folder"]):
                    raise Bad(f"{id_}: its file does not say where it is")
                files, home = from_folder(os.path.join(ROOT, at["folder"])), f"https://github.com/{REPO}/tree/main/{at['folder']}"
            else:
                if not full(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", at.get("repo")) or not full(r"[0-9a-f]{40}", at.get("commit")) or (at.get("path") and not path_ok(at["path"])):
                    raise Bad(f"{id_}: its file does not say where it is")
                files = from_commit(at["repo"], at["commit"], at.get("path", ""))
                home = f"https://github.com/{at['repo']}/tree/{at['commit']}" + (f"/{at['path']}" if at.get("path") else "")
            entry = look(files, PACKED_MAX if data else BYTES_MAX)
            if entry["id"] != id_:
                raise Bad(f"{id_}: it calls itself {entry['id']}")
            if "repo" in at and looked_at(entry) and at.get("reviewed") != at["commit"]:
                raise Bad(f"{id_}: nobody has looked at this commit")
            data = data or package(files)
            sha = hashlib.sha256(data).hexdigest()
            if prev and prev["sha256"] == sha:
                entry = prev
            else:
                if prev and version_key(entry["version"]) <= version_key(prev["version"]):
                    raise Bad(f"{id_}: it changed, so its version has to be after {prev['version']}")
                name = f"packages/{id_.replace('/', '.')}-{entry['version']}-{sha[:8]}.zip"
                with open(f"{out}/{name}", "wb") as f:
                    f.write(data)
                entry |= {"url": BASE + name, "size": len(data), "sha256": sha, "updated": today, "homepage": entry.get("homepage", home), "source": source}
                if id_.startswith("rcode/"):
                    entry["official"] = True
        for t in entry.get("themeIds", []):
            if themes.setdefault(t, id_) != id_:
                raise Bad(f"{id_}: a theme with the id {t} is {themes[t]}'s")
        entries.append(entry)
    # the packages of the index before stay for one more: an app may still hold that index
    for e in entries + was["plugins"]:
        name = e["url"].removeprefix(BASE)
        if name not in keep and not os.path.exists(f"{out}/{name}"):
            with open(os.path.join(old, name), "rb") as f, open(f"{out}/{name}", "wb") as g:
                g.write(f.read())
        keep.add(name)
    if len(entries) > OFFERS_MAX:
        raise Bad("more plugins than the app reads")
    entries.sort(key=lambda e: (not e.get("official"), e["name"].get("en-US", e["id"]).lower()))
    same = [dict(e) for e in entries] == was["plugins"]
    index = {"schema": 1, "serial": was["serial"] if same else max(int(time.time()), was["serial"] + 1), "plugins": entries}
    text = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode()
    if len(text) > INDEX_MAX:
        raise Bad("the index is larger than the app reads")
    with open(f"{out}/index.json", "wb") as f:
        f.write(text)
    print(f"{len(entries)} plugins, serial {index['serial']}{', nothing new' if same else ''}")
    output("changed", "false" if same else "true")


# ---- a submission (an issue) ----

def output(key, value):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{key}={value}\n")


def gh(*args, stdin=None):
    r = subprocess.run(["gh", "api", *args], input=stdin, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(f"gh api {args[0]}: {r.stderr.strip()}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def say(issue, body, label=None, close=False):
    at = f"repos/{REPO}/issues/{issue}"
    gh(f"{at}/comments", "--input", "-", stdin=json.dumps({"body": body}))
    if label:
        gh(f"{at}/labels", "--input", "-", stdin=json.dumps({"labels": [label]}))
    if close:
        gh(at, "-X", "PATCH", "--input", "-", stdin=json.dumps({"state": "closed", "state_reason": "completed"}))


def shown(s):
    """an author's words inside a code block: they stay in it"""
    return "\n".join("    " + re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2060-\u206f]", "?", x) for x in s.split("\n"))


def put_in(entry, repo, commit, path, reviewed, issue):
    owner, name = entry["id"].split("/")
    at = {"repo": repo, "commit": commit} | ({"path": path} if path else {}) | ({"reviewed": commit} if reviewed else {})
    os.makedirs(f"{ROOT}/plugins/{owner}", exist_ok=True)
    with open(f"{ROOT}/plugins/{owner}/{name}.json", "w") as f:
        f.write(json.dumps(at, indent=2) + "\n")
    me = ["git", "-c", f"user.name={ME}", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com"]
    subprocess.run([*me, "add", f"plugins/{owner}/{name}.json"], cwd=ROOT, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
        return False
    subprocess.run([*me, "commit", "-qm", f"{entry['id']} {entry['version']} (#{issue})"], cwd=ROOT, check=True)
    for _ in range(4):   # another submission may be put in at the same time
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=ROOT).returncode == 0:
            break
        subprocess.run([*me, "pull", "-q", "--rebase", "origin", "main"], cwd=ROOT, check=True)
    else:
        raise RuntimeError("the list could not be saved")
    output("listed", "true")
    return True


def newer(entry, old):
    was = next((e for e in old_index(old)["plugins"] if e["id"] == entry["id"]), None)
    if was and version_key(entry["version"]) <= version_key(was["version"]):
        raise Bad(f'version {was["version"]} is listed already: "version" has to be after it')


def submitted(event, old):
    """an issue opened or edited: -> what was said"""
    issue, author = event["issue"]["number"], event["issue"]["user"]["login"].lower()
    lines = [x.strip() for x in (event["issue"].get("body") or "").splitlines()]
    address = next((x for x in lines if x.startswith("https://github.com/")), None)
    if not address:
        raise Bad("there is no https://github.com/ address in it")
    repo, commit, path = resolve(address)
    entry = look(from_commit(repo, commit, path))
    owner = entry["id"].split("/")[0]
    if owner == "rcode":
        raise Bad('ids that start with "rcode/" are RCode\'s own')
    if owner != repo.split("/")[0].lower():
        raise Bad(f'the id has to start with the repository\'s owner: "{repo.split("/")[0].lower()}/..."')
    newer(entry, old)
    can = "\n".join(entry["rights"]) or "(only looks)"
    about = f"{entry['id']} {entry['version']}\n{json.dumps(entry['has'], ensure_ascii=False)}\n{can}"
    if not looked_at(entry) and author == owner:
        put_in(entry, repo, commit, path, False, issue)
        say(issue, f"Listed; it shows in RCode in a few minutes.\n已上架，几分钟后就能在 RCode 里看到。\n\n{shown(about)}", close=True)
        return "listed"
    mark = json.dumps({"repo": repo, "commit": commit, "path": path}).replace("--", "-\\u002d")
    say(issue, f"<!-- rcode-plugin {mark} -->\nThe checks passed. This one is looked at by a person before it is listed.\n检查通过。这类插件需要人工看过再上架。\n\n{shown(about)}\n\n"
               f"https://github.com/{repo}/tree/{commit}\n\nA maintainer lists exactly this commit with:\n\n    /approve {commit}", label="needs-review")
    return "waiting"


def approved(event, old):
    """a maintainer's "/approve <commit>": the commit the checks were run on and named, not whatever is there by now"""
    issue, comment = event["issue"]["number"], event["comment"]
    m = re.fullmatch(r"/approve ([0-9a-f]{40})\s*", comment["body"])
    if not m or comment["author_association"] not in ("OWNER", "MEMBER", "COLLABORATOR"):
        return "not for us"
    for c in gh(f"repos/{REPO}/issues/{issue}/comments?per_page=100"):
        said = re.match(r"<!-- rcode-plugin (\{.*\}) -->\n", c["body"]) if c["user"]["login"] == ME else None
        at = json.loads(said[1]) if said else None
        if at and at["commit"] == m[1]:
            entry = look(from_commit(at["repo"], at["commit"], at["path"]))
            if entry["id"].split("/")[0] != at["repo"].split("/")[0].lower():
                raise Bad("the id is not the repository's owner's")
            newer(entry, old)
            put_in(entry, at["repo"], at["commit"], at["path"], True, issue)
            say(issue, "Listed; it shows in RCode in a few minutes.\n已上架，几分钟后就能在 RCode 里看到。", close=True)
            return "listed"
    raise Bad("the checks were not run on that commit in this issue")


def submit():
    with open(os.environ["GITHUB_EVENT_PATH"]) as f:
        event = json.load(f)
    old = os.environ.get("MARKET_OLD", "market")
    try:
        print(approved(event, old) if "comment" in event else submitted(event, old))
    except Bad as e:
        say(event["issue"]["number"], f"Not listed / 没有上架:\n\n{shown(str(e))}\n\nEdit the issue to have it checked again. / 改好后编辑这个 issue 会重新检查。")
        print(f"refused: {e}")


def main(a):
    try:
        if a[:1] == ["check"] and len(a) == 2:
            if os.path.isfile(a[1]):
                with open(a[1], "rb") as f:
                    e = look(from_zip(f.read(PACKED_MAX + 1)), PACKED_MAX)
            else:
                e = look(from_folder(a[1]))
            print(f"{e['id']} {e['version']}: good\n" + json.dumps(e["has"], ensure_ascii=False) + "\n" + ("\n".join(e["rights"]) or "(only looks)"))
        elif a[:1] == ["build"] and len(a) == 3:
            build(a[1], a[2])
        elif a == ["submit"]:
            submit()
        else:
            print(__doc__)
            return 2
    except Bad as e:
        print(f"market: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
