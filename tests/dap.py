#!/usr/bin/env python3
"""Talks over the Debug Adapter Protocol (plan doc 04 §8, WP-39).

    tests/dap.py [--tool FILE] [--show] [--record] [WORD]...

The files tests/dap/*.talk have talks, each below a line `== NAME`, with one request a line:

    program: calls              what `launch` begins, if there's no launch of its own
    stopped: main               and it runs to this function first
    output: more                what it writes isn't compared with gdb's either
    next {"threadId":1}         a request with its arguments. gdb and npkdebug have to answer the same
    !exceptionInfo {…}          gdb can't do that, or does it wrong. What npkdebug says is in tests/dap/answers.txt, which --record writes anew
    ...stopped                  waits for an event
    open Locals/dog/name        opens lists of variables by their names, and compares what's in the last one
    begun                       the answer to `launch` or `attach`, which comes when the program has begun
    rest 0.3                    waits so many seconds

{program}, {sources}, {folder}, {core} and {pid} stand for what they say; {frame N} is the number that frame N had in the last stack, {ref PATH} that of
a list that was opened. Every message that npkdebug sends has to fit the protocol's own schema (tests/dap/schema.json, from
https://github.com/microsoft/debug-adapter-protocol at 331d489, MIT licence).
"""

import argparse
import concurrent.futures
import ctypes
import json
import os
import pathlib
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "cases"))
import harness  # noqa: E402

FOLDER = harness.ROOT / "tests/dap"
ANSWERS = FOLDER / "answers.txt"
SCHEMA = json.loads((FOLDER / "schema.json").read_text())["definitions"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "TERM": "dumb"}
FIRST = {"clientID": "tests", "adapterID": "npkdebug", "linesStartAt1": True, "columnsStartAt1": True, "supportsVariableType": True, "supportsVariablePaging": True, "supportsMemoryReferences": True}

# --- the schema -------------------------------------------------------------------------------------------------------------------------------

KINDS = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list, "null": type(None)}


def misfit(schema, value, where="message"):
    """What about a value doesn't fit a schema, or None. It knows what the protocol's schema uses."""
    if "$ref" in schema:
        return misfit(SCHEMA[schema["$ref"].rsplit("/", 1)[1]], value, where)
    for part in schema.get("allOf", []):
        if wrong := misfit(part, value, where):
            return wrong
    if "oneOf" in schema and all(misfit(s, value, where) for s in schema["oneOf"]):
        return f"{where}: none of several"
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if kinds and not any(isinstance(value, KINDS[k]) and not (isinstance(value, bool) and k != "boolean") for k in kinds):
        return f"{where}: {value!r} isn't {' or '.join(kinds)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where}: {value!r} isn't one of {schema['enum']}"
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                return f"{where} lacks {name}"
        for name, inner in schema.get("properties", {}).items():
            if name in value and (wrong := misfit(inner, value[name], f"{where}.{name}")):
                return wrong
        if isinstance(more := schema.get("additionalProperties"), dict):
            for name in value.keys() - schema.get("properties", {}).keys():
                if wrong := misfit(more, value[name], f"{where}.{name}"):
                    return wrong
    if isinstance(value, list) and "items" in schema:
        for i, one in enumerate(value):
            if wrong := misfit(schema["items"], one, f"{where}[{i}]"):
                return wrong
    return None


def named(name, kind):
    return (name[:1].upper() + name[1:]).replace("GotoR", "GotoR") + kind


def unfit(message):
    """What about a message doesn't fit the protocol, or None."""
    if message["type"] == "event":
        name = named(message["event"], "Event")
    elif not message.get("success"):
        return misfit(SCHEMA["Response"], message)
    else:
        name = named(message["command"], "Response")
    return misfit(SCHEMA[name], message, name) if name in SCHEMA else f"there's no {name}"


# --- a talk -----------------------------------------------------------------------------------------------------------------------------------

PR_SET_PTRACER, PR_SET_PTRACER_ANY = 0x59616D61, -1
# What gdb says to its own user, among what the program writes
GDBS_OWN = re.compile(r"(No symbol table is loaded|No source file named|Function \"|No compiled code for line|Breakpoint \d+ |Hardware watchpoint|\[Switching to|\[Thread |Using host|Missing separate|warning: |Note: |\[New |\[Inferior |Catchpoint |Temporary breakpoint)")


class Adapter:
    def __init__(self, tool, folder):
        words = [*tool, "-q", "-nx", "-iex", "set debug-file-directory /nonexistent", "-i=dap"]
        self.process = subprocess.Popen(words, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=folder, env=ENV, start_new_session=True)
        self.came, self.seq, self.misfits = queue.Queue(), 0, []
        self.answers, self.waiting, self.events = {}, set(), []
        self.stops, self.output, self.refs, self.frames, self.over = {}, "", {}, [], False
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        stream = self.process.stdout
        while True:
            length = None
            while (line := stream.readline()) not in (b"\r\n", b""):
                if line.lower().startswith(b"content-length:"):
                    length = int(line.split(b":")[1])
            if length is None:
                break
            text = stream.read(length)
            try:
                self.came.put(json.loads(text))
            except ValueError as e:
                self.misfits.append(f"it isn't JSON: {e}: {text[:400]!r}")
        self.came.put(None)

    def take(self, seconds):
        """The next message, noted where it belongs. None if there's none any more."""
        try:
            m = self.came.get(timeout=seconds)
        except queue.Empty:
            return "silence"
        if m is None:
            return None
        if wrong := unfit(m):
            self.misfits.append(f"{wrong}: {json.dumps(m)[:300]}")
        if m["type"] == "response":
            self.answers[m["request_seq"]] = m
        elif m["event"] == "output":
            text = m["body"]["output"]
            if m["body"].get("category") in ("stdout", "console") and not GDBS_OWN.match(text):
                self.output += text
        else:
            self.events.append(m)
            self.over = self.over or m["event"] == "terminated"
        return m

    def send(self, command, arguments):
        self.seq += 1
        m = {"seq": self.seq, "type": "request", "command": command}
        if arguments is not None:
            m["arguments"] = arguments
        b = json.dumps(m, ensure_ascii=self.seq % 2 == 0).encode()                            # letters as they are, or by their numbers
        try:
            self.process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(b) + b)
            self.process.stdin.flush()
        except BrokenPipeError:
            pass
        return self.seq

    def until(self, done, seconds=30):
        end = time.monotonic() + seconds
        while not done():
            m = self.take(max(0.01, end - time.monotonic()))
            if m is None:
                return "it has ended"
            if m == "silence":
                return f"nothing more in {seconds} seconds"
        return None

    def ask(self, command, arguments):
        n = self.send(command, arguments)
        trouble = self.until(lambda: n in self.answers)
        return {"success": False, "message": trouble} if trouble else self.answers[n]

    def end(self):
        if self.process.stdin:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
        try:
            self.process.wait(20)
        except subprocess.TimeoutExpired:
            self.process.kill()
            return "it doesn't end"
        said = self.process.stderr.read().decode(errors="replace")
        return said.strip() or None


def without(value, names):
    if isinstance(value, dict):
        return {k: without(v, names) for k, v in value.items() if k not in names}
    return [without(v, names) for v in value] if isinstance(value, list) else value


def plain(value, pid, folder):
    """What each run has of its own."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    text = re.sub(r'"systemProcessId": \d+', '"systemProcessId": 0', text)
    text = re.sub(r"system-supplied DSO at 0x\w+", "system-supplied DSO", text)
    text = re.sub(r"Thread (?!0x)\d+", "Thread N", text)
    text = text.replace(str(harness.SOURCES), "SOURCES").replace(str(harness.BUILT), "BUILT")
    # Where libraries and the stack lie depends on the system and on how long the names of the files are
    text = re.sub(r"\b0x7[0-9a-f]{11}\b", "0xHIGH", text)
    text = re.sub(r"process \d+", "process N", re.sub(r"LWP \d+", "LWP N", text))
    text = text.replace(folder, "FOLDER")
    # A table is as wide as those numbers are long
    text = re.sub(r" {2,}", "  ", text)
    return json.loads(re.sub(rf"(?<![0-9a-z]){pid}(?![0-9a-z])", "PID", text) if pid else text)          # and not amid an address


# What npkdebug says besides what gdb does
MORE = ["evaluateName", "totalFrames", "description", "text", "addressRange", "presentationHint", "symbol", "unreadableBytes", "bytesWritten", "start", "reason_of"]


def same(theirs, mine):
    """Whether an answer of gdb is in one of ours. We may say more, in members that are known for it."""
    if isinstance(theirs, dict) and isinstance(mine, dict):
        if theirs.get("reason") == "pending" and not theirs.get("verified") and mine.get("verified"):
            return True                             # gdb reads the program later, so it can't know yet
        if theirs.get("event") == "process":
            theirs = {"event": "process", "body": {**theirs["body"], "startMethod": theirs["body"]["startMethod"].replace("process", "launch")}}
            mine = {"event": "process", "body": {k: v for k, v in mine["body"].items() if k in theirs["body"]}}
        if "instruction" in mine:
            theirs = {k: v for k, v in theirs.items() if k != "location" or k in mine}         # it's the same as that of the one in front
        if str(mine.get("path", "")).endswith("/" + str(theirs.get("path"))):
            theirs = {**theirs, "path": mine["path"]}                                          # gdb leaves the folder out there
        return all(k in mine and same(v, mine[k]) for k, v in theirs.items()) and all(k in theirs or k in MORE for k in mine)
    if isinstance(theirs, list) and isinstance(mine, list):
        return len(theirs) == len(mine) and all(map(same, theirs, mine))
    if isinstance(theirs, str) and isinstance(mine, str) and "(...)" in mine:
        theirs = theirs.replace("(void)", "(...)")  # gdb says that a function with any parameters has none
    return theirs == mine or (theirs, mine) in WORDS


# The protocol has a word of its own for what gdb says
WORDS = [("stopped", "entry"), ("signal", "exception")]


class Talk:
    def __init__(self, name, lines):
        self.name = name
        self.program = next((x.split(":", 1)[1].strip() for x in lines if x.startswith("program:")), "calls")
        self.first = next((x.split(":", 1)[1].strip() for x in lines if x.startswith("stopped:")), None)
        self.writes_more = "output: more" in lines
        self.lines = [x for x in lines if x.strip() and x != "output: more" and not x.startswith(("program:", "stopped:", "#"))]

    def had(self, tool, ours):
        """What's to compare of each line: its words, whether gdb counts, and what was said."""
        out, guest, refused = [], None, False
        with tempfile.TemporaryDirectory(prefix="npkdebug-dap-") as folder:
            a = Adapter(tool, harness.SOURCES)
            try:
                program = str(harness.build(self.program))
                if any("{pid}" in x for x in self.lines):
                    guest = subprocess.Popen([program], preexec_fn=lambda: ctypes.CDLL(None).prctl(PR_SET_PTRACER, ctypes.c_ulong(PR_SET_PTRACER_ANY), 0, 0, 0), stdout=subprocess.DEVNULL)
                    time.sleep(0.3)

                if any("{core}" in x for x in self.lines):
                    subprocess.run(["gdb", "-q", "-nx", "-batch", "-ex", "break leaf if n == 3", "-ex", "run", "-ex", f"gcore {folder}/core", program], capture_output=True, cwd=harness.SOURCES, env=ENV)

                def filled(text):
                    for k, v in (("{program}", program), ("{sources}", str(harness.SOURCES)), ("{folder}", folder), ("{core}", f"{folder}/core"), ("{pid}", str(guest.pid) if guest else "")):
                        text = text.replace(k, v)
                    text = re.sub(r"\{frame (\d+)\}", lambda m: str(a.frames[int(m[1])] if int(m[1]) < len(a.frames) else 9999), text)
                    return re.sub(r"\{ref ([^}]+)\}", lambda m: str(a.refs.get(m[1], 9999)), text)

                if not any(x.startswith(("initialize", "!initialize")) for x in self.lines):
                    a.ask("initialize", FIRST)
                if not any(x.lstrip("!").startswith(("launch", "attach")) for x in self.lines):
                    a.send("launch", {"program": program})
                    a.until(lambda: any(e["event"] == "initialized" for e in a.events))
                if self.first:
                    a.ask("setFunctionBreakpoints", {"breakpoints": [{"name": self.first}]})
                    a.ask("configurationDone", None)
                    a.until(lambda: any(e["event"] == "stopped" for e in a.events))
                    a.ask("setFunctionBreakpoints", {"breakpoints": []})
                    self.news(a)
                    a.stops = {}
                for line in self.lines:
                    if out and out[-1][1] and "nothing more in" in str(out[-1][2]):
                        break                       # whoever is silent once stays so
                    own = line.startswith("!")
                    command, _, words = line.lstrip("!").partition(" ")
                    if own and not ours and a.over:
                        out.append((line, False, "gdb's program has ended"))       # it would be silent for long
                        continue
                    if command.startswith("..."):
                        name = command[3:]
                        # What was refused, or has ended, doesn't stop any more
                        ends = {name, "terminated"} if name == "stopped" else {name}
                        trouble = None if own and refused else a.until(lambda: any(e["event"] in ends for e in a.events))
                        time.sleep(0.05)
                        while not a.came.empty():
                            a.take(0)
                        out.append((line, not own, trouble or self.news(a)))
                    elif command == "begun":
                        trouble = a.until(lambda: begin in a.answers)
                        out.append((line, not own, trouble or self.told(a.answers[begin])))
                    elif command == "rest":
                        time.sleep(float(words))
                    elif command == "open":
                        out.append((line, not own, self.opened(a, words)))
                    else:
                        arguments = json.loads(filled(words)) if words else None
                        if command in ("launch", "attach"):
                            begin = a.send(command, arguments)
                            a.until(lambda: any(e["event"] == "initialized" for e in a.events) or a.seq in a.answers)
                            if own:
                                out.append((line, False, self.told(a.answers[a.seq]) if a.seq in a.answers else "it waits"))
                            continue
                        answer = a.ask(command, arguments)
                        refused = isinstance(answer, dict) and answer.get("success") is False
                        self.note(a, command, arguments, answer)
                        out.append((line, not own, self.told(answer)))
            finally:
                trouble = a.end()
                if guest:
                    guest.kill()
                    guest.wait()
            # What the program wrote last may come behind the word that it has ended. What comes through a pipe and what comes at once have no order
            while a.take(5) not in (None, "silence"):
                pass
            out.append(("what it writes", not self.writes_more, "\n".join(sorted(a.output.split("\n")))))
            if ours and trouble:
                out.append(("the end", True, trouble))
            out = [(line, both, plain(said, guest and guest.pid, folder)) for line, both, said in out]
        return out, a.misfits

    def told(self, answer):
        # Which of both lists a part belongs to is a matter of taste
        body = without(answer.get("body") or {}, ["variablesReference", "id", "frameId"])
        for s in body.get("scopes", []):
            if s["name"] == "Registers":
                s["namedVariables"] = 0             # how many there are depends on the processor
        if answer.get("command") == "setVariable":
            body.pop("name", None)                  # gdb says it again, and the protocol knows nothing of it
        return self.counted(body) if answer["success"] else "error: " + answer.get("message", "")

    def counted(self, v):
        return {("variables" if k in ("indexedVariables", "namedVariables") else k): x for k, x in v.items()}

    def note(self, a, command, arguments, answer):
        body = answer.get("body") or {}
        if command == "stackTrace":
            a.frames = [f["id"] for f in body.get("stackFrames", [])]
        if command == "scopes":
            a.refs = {s["name"]: s["variablesReference"] for s in body.get("scopes", [])}
        if command == "evaluate" and body.get("variablesReference"):
            a.refs[arguments["expression"]] = body["variablesReference"]
        for b in body.get("breakpoints", []):
            if "id" in b:
                a.stops[b["id"]] = b

    def news(self, a):
        """The events since somebody asked last, each breakpoint only as it is now."""
        kept = []
        for e in a.events:
            body = e.get("body") or {}
            if e["event"] == "breakpoint":
                b = body["breakpoint"]
                if body["reason"] == "removed":
                    a.stops.pop(b.get("id"), None)
                else:
                    a.stops[b.get("id")] = b
            elif e["event"] not in ("initialized", "continued"):
                kept.append(e)
        a.events = []
        # gdb may take a thread that has just ended for a new one, which then ends again. So what comes and goes in between isn't compared
        new, gone = {}, set()
        for i, e in enumerate(kept):
            if e["event"] == "thread":
                n = e["body"]["threadId"]
                if e["body"]["reason"] == "started":
                    new[n] = i
                elif n in new:
                    gone |= {new.pop(n), i}
        kept = [e for i, e in enumerate(kept) if i not in gone]
        kept = [without(e, ["seq", "id"]) for e in kept]
        kept.sort(key=lambda e: json.dumps(without(e, MORE), sort_keys=True))
        kept.sort(key=lambda e: {"stopped": 1, "exited": 2, "terminated": 3}.get(e["event"], 0))
        return {"events": kept, "breakpoints": [a.stops[k] for k in sorted(a.stops, key=str)]}

    def opened(self, a, path):
        """Opens the lists of a path one after the other. The last one is the answer."""
        so_far, names = "", path.split("/")
        for i, name in enumerate(names):
            so_far = so_far + "/" + name if so_far else name
            ref = a.refs.get(so_far)
            if not ref:
                return f"{so_far} can't be opened"
            answer = a.ask("variables", {"variablesReference": ref})
            if not answer["success"]:
                return "error: " + answer["message"]
            for v in answer["body"]["variables"]:
                a.refs[f"{so_far}/{v['name']}"] = v["variablesReference"]
        if path == "Globals":
            answer["body"]["variables"].sort(key=lambda v: v["name"])
        return [{**self.counted(without(v, ["variablesReference"])), "opens": bool(v["variablesReference"] and v.get("namedVariables", v.get("indexedVariables")) != 0)} for v in answer["body"]["variables"]]


def rubbish(tool):
    """What no client should send. npkdebug passes it over or says no, and goes on."""
    deep = "[" * 5000 + "]" * 5000
    bodies = [b"", b"{", b"null", b"[]", b"7", b'"text"', b"{}", b'{"type":"request"}', b'{"type":"request","seq":1}', b'{"type":"request","seq":"x","command":7}', b'{"type":"event","event":"stopped"}',
              b'{"seq":1,"type":"request","command":"threads"', b'{"seq":1,"type":"request","command":"threads",}', b'{"seq":1e99,"type":"request","command":"threads","arguments":[]}', b"\xff\xfe\x00", deep.encode(),
              b'{"seq":1,"type":"request","command":"evaluate","arguments":{"expression":"\\ud800\\u12","context":"repl"}}', b'{"seq":1,"type":"request","command":"setBreakpoints","arguments":{"source":7,"breakpoints":{"a":[]}}}',
              b'{"seq":1,"type":"request","command":"variables","arguments":{"variablesReference":-9223372036854775808}}', b'{"seq":1,"type":"request","command":"readMemory","arguments":{"memoryReference":"0xffffffffffffffff","offset":9223372036854775807,"count":99999999999}}',
              b'{"seq":1,"type":"request","command":"disassemble","arguments":{"memoryReference":"0x7fffffffffff","instructionOffset":-9223372036854775808,"instructionCount":5}}', b'{"seq":1,"type":"request","command":"launch","arguments":{"program":["a"],"args":{"b":1},"env":[1]}}',
              json.dumps({"seq": 1, "type": "request", "command": "evaluate", "arguments": {"expression": "print 1 " + "+ 1" * 30000, "context": "repl"}}).encode()]
    wrong = []
    for body in bodies:
        for head in (b"Content-Length: %d\r\n\r\n" % len(body), b"X: y\r\ncontent-type: z\r\nContent-Length:%d\r\n\r\n" % len(body)):
            a = Adapter(tool, harness.SOURCES)
            a.ask("initialize", FIRST)
            a.process.stdin.write(head + body)
            a.process.stdin.flush()
            a.seq = 100
            answer = a.ask("threads", None)
            trouble = a.end()
            if not answer["success"] or a.misfits or trouble:
                wrong.append(f"after {body[:80]!r}: {answer} {a.misfits} {trouble}")
    for head in (b"Content-Length: x\r\n\r\n", b"nothing at all\r\n\r\n", b"Content-Length: -5\r\n\r\n", b"Content-Length: 99999999999999999999\r\n\r\n"):
        a = Adapter(tool, harness.SOURCES)
        a.process.stdin.write(head)
        a.process.stdin.flush()
        answer = a.ask("threads", None)
        trouble = a.end()
        if not answer["success"] or trouble:
            wrong.append(f"after the head {head!r}: {answer} {trouble}")
    return 2 * len(bodies) + 4, wrong


def talks(words):
    for file in sorted(FOLDER.glob("*.talk")):
        for part in re.split(r"(?m)^== ", file.read_text())[1:]:
            name, *lines = part.splitlines()
            if not words or any(w in name or w == file.stem for w in words):
                yield Talk(name.strip(), lines)


def shown(said):
    return said if isinstance(said, str) else json.dumps(said, sort_keys=True, ensure_ascii=False)


def first_difference(theirs, mine, where=""):
    if isinstance(theirs, dict) and isinstance(mine, dict):
        for k in theirs:
            if k not in mine or not same(theirs[k], mine[k]):
                return first_difference(theirs[k], mine.get(k, "(nothing)"), f"{where}.{k}")
        more = [k for k in mine if k not in theirs and k not in MORE]
        if more:
            return f"{where}.{more[0]}", "(nothing)", mine[more[0]]
    if isinstance(theirs, list) and isinstance(mine, list):
        for i, (x, y) in enumerate(zip(theirs, mine)):
            if not same(x, y):
                return first_difference(x, y, f"{where}[{i}]")
        if len(theirs) != len(mine):
            return f"{where}[{min(len(theirs), len(mine))}]", *((a[min(len(theirs), len(mine))] if len(a) > min(len(theirs), len(mine)) else "(nothing)") for a in (theirs, mine))
    return where, theirs, mine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", default=str(harness.ROOT / "build/npkdebug"))
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("words", nargs="*")
    want = parser.parse_args()
    ours = [str(pathlib.Path(want.tool).resolve())]
    all_talks = list(talks(want.words))
    known = {}
    if ANSWERS.is_file():
        for block in re.split(r"(?m)^== ", ANSWERS.read_text())[1:]:
            title, _, rest = block.partition("\n")
            known[title] = rest.rstrip("\n")
    with concurrent.futures.ThreadPoolExecutor(max(2, len(os.sched_getaffinity(0)) // 4)) as pool:
        both = list(pool.map(lambda t: (t.had(["gdb"], False), t.had(ours, True)), all_talks))
    wrong, count, messages = [], 0, 0
    for talk, ((theirs, _), (mine, misfits)) in zip(all_talks, both):
        wrong += [f"{talk.name}: it doesn't fit the schema: {m}" for m in misfits]
        seen = {}
        for n, (line, counts, said) in enumerate(mine):
            gdbs = theirs[n][2] if n < len(theirs) else None
            if want.show:
                print(f"{talk.name}: {line}\n  gdb:      {shown(gdbs)[:1500]}\n  npkdebug: {shown(said)[:1500]}")
            count += 1
            seen[line] = seen.get(line, 0) + 1
            title = f"{talk.name}: {line}" + (f"   ({seen[line]})" if seen[line] > 1 else "")
            if not counts:
                if want.record:
                    known[title] = json.dumps(said, sort_keys=True, ensure_ascii=False, indent=1)
                elif known.get(title) != json.dumps(said, sort_keys=True, ensure_ascii=False, indent=1):
                    wrong.append(f"{title}\n  it should say: {known.get(title, '(nothing is recorded)')[:900]}\n  it says:       {shown(said)[:900]}")
            elif line == "the end":
                wrong.append(f"{talk.name}: at the end: {said}")
            elif not same(gdbs, said):
                where, x, y = first_difference(gdbs, said)
                wrong.append(f"{title}\n  at {where}\n  gdb:      {shown(x)[:900]}\n  npkdebug: {shown(y)[:900]}")
    if not want.words:
        n, bad = rubbish(ours)
        count, wrong = count + n, wrong + bad
    if want.record:
        ANSWERS.write_text("".join(f"== {k}\n{v}\n" for k, v in known.items()))
    print("\n".join(wrong))
    print(f"dap: {count - len(wrong)} of {count} answers in {len(all_talks)} talks are as they should be")
    return 1 if wrong or not all_talks else 0


if __name__ == "__main__":
    sys.exit(main())
