"""Mock test: fake session + scripted model replies exercise solve() end to end."""
import asyncio, json, os, sys, types

os.environ["MODEL_NAME"] = "claude-opus-5-5"
os.environ.setdefault("OPENAI_API_KEY", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve


class FakeSession:
    def __init__(self):
        self.workdir = "/work"
        self.instruction = "Compute the bearing capacity and write /work/out/report.md"
        self.final_message = ""
        self.files = {}
        self.logs = []

    def time_left(self):
        return 3600.0

    async def log(self, msg):
        self.logs.append(msg)

    async def usage(self, *a):
        pass

    async def exec(self, command, timeout_sec=120):
        # emulate the deterministic-check heredoc + recompute run
        if "validate_file" in command:
            return {"exit_code": 0, "output": "OK   /work/out/report.md text chars=42\n"}
        if "recompute.py" in command:
            return {"exit_code": 0, "output": "recompute ok\n"}
        return {"exit_code": 0, "output": "ok\n"}

    async def read_file(self, path):
        return self.files.get(path, b"").encode() if isinstance(self.files.get(path), str) else b""

    async def write_file(self, path, content):
        self.files[path] = content
        return len(content.encode())


def msg(content=None, tool_calls=None):
    m = types.SimpleNamespace(content=content, tool_calls=tool_calls)
    m.model_dump = lambda exclude_none=True: (
        {"role": "assistant", "content": content,
         **({"tool_calls": tool_calls} if tool_calls else {})})
    return m


def reply(message, finish="stop"):
    return types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=message, finish_reason=finish)],
        usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=5,
                                    prompt_tokens_details=None))


class FakeClient:
    def __init__(self):
        self.calls = 0
        self.chat = types.SimpleNamespace(completions=self)

    async def create(self, **kw):
        self.calls += 1
        n = self.calls
        if n == 1:  # planner
            return reply(msg("Plan.\n```json\nMANIFEST [{\"path\": \"/work/out/report.md\", "
                             "\"format\": \"md\", \"must_contain\": [\"capacity\"], "
                             "\"numeric_checks\": [\"q_ult recomputed\"]}]\n```"))
        if n == 2:  # worker: write file
            tc = [{"id": "c1", "type": "function",
                   "function": {"name": "write_file",
                                "arguments": json.dumps({"path": "/work/out/report.md",
                                                         "content": "# Report\ncapacity = 300 kPa\n"})}}]
            return reply(msg(None, tc), finish="tool_calls")
        if n == 3:  # worker final
            return reply(msg("Deliverable /work/out/report.md written; q_ult=300 kPa; checks passed."))
        return reply(msg("PASS"))  # verifier


async def main():
    serve.client = FakeClient()
    s = FakeSession()
    out = await serve.solve(s)
    assert "/work/out/report.md" in s.files, "deliverable not written"
    assert "/work/engkit.py" in s.files, "engkit not injected"
    assert any("deterministic checks" in l for l in s.logs), "checks not run"
    print("MOCK TEST PASS:", out[:80])


if __name__ == "__main__":
    asyncio.run(main())
