// A to-do list for RCode, and an example of a plugin with a program: an MCP server over stdin and stdout, one JSON message
// a line. Written for osascript, which every Mac has, so there is nothing to install. The format: docs/format.md.
ObjC.import("Foundation");
ObjC.import("stdlib");

const env = $.NSProcessInfo.processInfo.environment;
const FILE = ObjC.unwrap(env.objectForKey("RCODE_PLUGIN_DATA")) + "/todo.json";
const MAX = 1000;          // things in the list
const TEXT_MAX = 500;      // characters of one

const input = $.NSFileHandle.fileHandleWithStandardInput;
const output = $.NSFileHandle.fileHandleWithStandardOutput;
let chinese = false;
let items = load();        // {id, text, project, done}
let last = items.length;   // the last id given
let asked = 0;

const t = (en, zh) => (chinese ? zh : en);

// ---- the list on disk ----

function load() {
  const text = $.NSString.stringWithContentsOfFileEncodingError(FILE, $.NSUTF8StringEncoding, null);
  try {
    const kept = JSON.parse(ObjC.unwrap(text));
    return Array.isArray(kept.items) ? kept.items.filter((i) => typeof i.text === "string").map((i, n) => Object.assign(i, { id: n + 1 })) : [];
  } catch (e) {
    return [];
  }
}

function save() {
  const text = $(JSON.stringify({ items: items }));
  if (!text.writeToFileAtomicallyEncodingError(FILE, true, $.NSUTF8StringEncoding, null)) throw new Error(t("The list could not be saved", "清单没能保存"));
  send({ method: "notifications/resources/updated", params: { uri: "panel://list" } });
}

// ---- the panel ----

function panel() {
  const left = items.filter((i) => !i.done).length;
  const rows = items.map((i) => ({
    type: "item", title: i.text, detail: i.project || "", checked: !!i.done, do: "check", with: { id: i.id },
    children: [
      { type: "button", icon: "message-square", title: t("Put in the message", "放进输入框"), do: "insert", with: { id: i.id } },
      { type: "button", icon: "trash-2", title: t("Delete", "删除"), do: "delete", with: { id: i.id } },
    ],
  }));
  const children = [{
    type: "line", children: [
      { type: "input", id: "text", placeholder: t("What is to be done?", "要做什么？"), do: "add", clear: true },
      { type: "button", title: t("Add", "加入"), style: "primary", do: "add" },
    ],
  }];
  if (!rows.length) {
    children.push({ type: "empty", icon: "list-checks", title: t("Nothing to do", "没有待办"),
      text: t("Add something above, or select a text and choose Add to to-do.", "在上面输入，或选中一段文字后点“加入待办”。") });
  } else {
    children.push({ type: "list", children: rows }, {
      type: "line", children: [
        { type: "text", tone: "muted", text: t(`${left} of ${items.length} left`, `共 ${items.length} 件，还剩 ${left} 件`) },
        { type: "button", title: t("Remove the done ones", "清除已完成"), do: "clear", disabled: left === items.length,
          confirm: t("The ones that are done are removed from the list.", "已完成的会从清单里删除。") },
      ],
    });
  }
  return { title: t("To-do", "待办") + (left ? ` (${left})` : ""), children: children };
}

// ---- what is asked of it ----

const line = (i) => `- [${i.done ? "x" : " "}] ${i.text}`;

const tools = {
  add(a, target) {
    // from a selection ("text"), or the panel: its input used (its value), or the button beside it (the inputs' texts)
    const said = String(a.text || a.value || (a.fields && a.fields.text) || "").replace(/\s+/g, " ").trim();
    if (!said) return "";
    if (items.length >= MAX) throw new Error(t("The list is full", "清单满了"));
    const folder = (target && target.folder) || "";
    items.push({ id: ++last, text: Array.from(said).slice(0, TEXT_MAX).join(""), project: folder.split("/").pop(), done: false });
    save();
    return a.text ? t("Added to the to-do list", "已加入待办") : "";
  },
  check(a) { items.filter((i) => i.id === a.id).forEach((i) => { i.done = !!a.value; }); save(); },
  delete(a) { items = items.filter((i) => i.id !== a.id); save(); },
  clear() { items = items.filter((i) => !i.done); save(); },
  insert(a, target) {
    const some = items.filter((i) => (a.id ? i.id === a.id : !i.done));
    if (!some.length) return t("Nothing to do", "没有待办");
    send({ id: ++asked, method: "rcode/draft", params: { text: some.length === 1 ? some[0].text : some.map(line).join("\n"), target: target } });
  },
};

function call(p) {
  const f = Object.prototype.hasOwnProperty.call(tools, p.name) ? tools[p.name] : null;
  if (!f) throw new Error("no such tool: " + p.name);
  const said = f(p.arguments || {}, (p._meta || {})["rcode/target"]);
  return { content: said ? [{ type: "text", text: said }] : [] };
}

function language(tag) { chinese = /^zh/i.test(String(tag || "")); }

function answer(method, p) {
  switch (method) {
    case "initialize":
      language((((p.capabilities || {}).experimental || {}).rcode || {}).language);
      return { protocolVersion: p.protocolVersion, serverInfo: { name: "todo", version: "1.0.0" }, capabilities: { tools: {}, resources: { subscribe: true } } };
    case "ping": return {};
    case "tools/list": return { tools: Object.keys(tools).map((name) => ({ name: name, inputSchema: { type: "object" } })) };
    case "tools/call":
      try { return call(p); } catch (e) { return { isError: true, content: [{ type: "text", text: e.message }] }; }
    case "resources/read":
      return { contents: [{ uri: p.uri, mimeType: "application/json", text: JSON.stringify(panel()) }] };
  }
  return null;
}

// ---- the connection ----

function send(message) {
  const text = $(JSON.stringify(Object.assign({ jsonrpc: "2.0" }, message)) + "\n");
  output.writeData(text.dataUsingEncoding($.NSUTF8StringEncoding));
}

function received(text) {
  let m;
  try { m = JSON.parse(text); } catch (e) { return; }
  if (!m.method) return;   // an answer to one of ours
  if (m.id === undefined) {
    if (m.method === "notifications/rcode/settings") {
      language(m.params.language);
      send({ method: "notifications/resources/updated", params: { uri: "panel://list" } });
    }
    return;
  }
  const result = answer(m.method, m.params || {});
  send(result ? { id: m.id, result: result } : { id: m.id, error: { code: -32601, message: "no such method" } });
}

function run() {
  let waiting = "";   // bytes, a character each: a chunk can end inside a letter
  for (;;) {
    const chunk = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(input.availableData, $.NSISOLatin1StringEncoding));
    if (!chunk) return;   // RCode closed it: the end
    const lines = (waiting + chunk).split("\n");
    waiting = lines.pop();
    for (const bytes of lines) received(decodeURIComponent(escape(bytes)));
  }
}
