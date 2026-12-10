# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 0); not part of Anthropic's original release.

"""Runs the experiments through Claude Code (a Claude subscription) in place of an API key.

Two adapters, both driving the `claude` program that is already signed in on this machine:

CascadeAgent    one `claude -p` process per call, for information_cascades.collect. The lab's
                system prompt replaces Claude Code's, no built-in tool is offered, and the reply
                schema is passed as --json-schema.

SessionSDK      stands where the harness's Client expects an SDK client. Each seat is one
                long-lived Claude Code session (through the claude-agent-sdk package). The world's
                tools are offered as in-process MCP tools; when the model calls one, the call is
                handed to the harness as that request's reply, and the tool's answer is whatever
                the harness sends back as the tool result in the seat's next request.

Both report each reply's usage block, so the spend counter prices every call at API list prices.
Nothing is billed at those prices: the calls draw on the subscription's usage limits.

What differs from a direct API call, and so from the paper's runs:

- Claude Code adds text of its own around the system prompt (about 590 tokens on Haiku 5.5, measured
  by overhead()), and --json-schema is carried out with a tool of Claude Code's own, not with the
  API's output_config. The token counts are therefore higher than the API's by a fixed amount for
  each call. The ledger holds the counts as reported.
- Claude Code writes the prompt cache with the 1-hour duration (2x input); the harness on the API
  uses the 5-minute one (1.25x).
- In a session, tools are named mcp__world__NAME, the request's max_tokens and tool_choice are not
  sent (CLAUDE_CODE_MAX_OUTPUT_TOKENS is set from the first request's max_tokens), and the
  conversation is kept by Claude Code, not re-sent by the harness. The API run asks for one tool
  call a reply (disable_parallel_tool_use); Claude Code cannot. If a reply holds several calls, the
  first is carried out and the rest are refused with an error result, so the world never sees them
  (on the API, the harness would refuse them all). Seat.take_back() has no effect on the session.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import os
import random
import tempfile
import time
from typing import Any

# Set by Client.send() around each request, so that SessionSDK knows which seat is asking
CURRENT_META: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
    "claude_code_meta", default={}
)

SERVER = "world"
THINKING_OFF_BODY = '{"thinking":{"type":"disabled"},"context_management":null}'
BUSY_TRIES = 8
ONE_CALL = (
    "Only one tool call can be made in a reply. The first call of this reply was carried out; "
    "this one was not. Make one call at a time."
)
# A tool call waits here from the end of one of a seat's turns to its next: the other seats play
# in between
TOOL_WAIT_MS = str(24 * 3600 * 1000)


def _empty_folder() -> str:
    """A folder with nothing in it to start Claude Code in, so that it finds no CLAUDE.md, no
    settings and no git repository to describe."""
    return tempfile.mkdtemp(prefix="claude-code-cwd-")


def _add_usage(total: dict[str, Any], one: dict[str, Any]) -> dict[str, Any]:
    for k, v in (one or {}).items():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            total[k] = (total.get(k) or 0) + v
        elif isinstance(v, dict) and k in ("cache_creation", "output_tokens_details"):
            total[k] = _add_usage(dict(total.get(k) or {}), v)
    return total


# ---------------------------------------------------------------------------------------------
# One process per call (information cascades)
# ---------------------------------------------------------------------------------------------


class CallFailed(Exception):
    def __init__(self, why: str, detail: str) -> None:
        super().__init__(f"{why}: {detail}")
        self.why, self.detail = why, detail


async def one_call(
    model: str,
    system: str,
    user: str,
    *,
    schema: dict[str, Any] | None = None,
    max_tokens: int | None = None,
    cwd: str | None = None,
    timeout_s: float = 300.0,
    thinking_off: bool = False,
) -> dict[str, Any]:
    """One `claude -p` call: the result object Claude Code prints with --output-format json."""
    argv = [
        "claude", "-p", "--model", model, "--system-prompt", system,
        "--tools", "", "--strict-mcp-config", "--setting-sources", "",
        "--disable-slash-commands", "--no-session-persistence", "--output-format", "json",
    ]  # fmt: skip
    if schema is not None:
        argv += ["--json-schema", json.dumps(schema)]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    if max_tokens:
        env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] = str(max_tokens)
    if thinking_off:
        # Claude Code's own settings for this (MAX_THINKING_TOKENS=0, --thinking disabled,
        # CLAUDE_CODE_DISABLE_THINKING) left Haiku 5.5 thinking when tested on 10 December 2026.
        # This sets the request's field itself, and drops the context-management field that the
        # API refuses beside it.
        env["CLAUDE_CODE_EXTRA_BODY"] = THINKING_OFF_BODY
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd or _empty_folder(),
        env=env,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(user.encode("utf-8")), timeout_s)
    except asyncio.TimeoutError:
        proc.kill()
        raise CallFailed("timeout", f"no reply within {timeout_s:g} s") from None
    try:
        got = json.loads(out.decode("utf-8", "replace"))
    except ValueError:
        raise CallFailed(
            "no_result", (err.decode("utf-8", "replace") or out.decode("utf-8", "replace"))[:400]
        ) from None
    if not isinstance(got, dict):
        raise CallFailed("no_result", str(got)[:400])
    return got


def _busy(got: dict[str, Any]) -> bool:
    words = (str(got.get("result")) + " " + str(got.get("errors"))).lower()
    return got.get("api_error_status") in (429, 500, 502, 503, 529) or any(
        w in words for w in ("overloaded", "rate limit", "rate_limit", "usage limit")
    )


class CascadeAgent:
    """Stands in for information_cascades.collect.Live: the same arguments and the same reply."""

    def __init__(
        self,
        model_id,
        max_tokens,
        concurrency,
        log,
        spend=None,
        final_error=Exception,
        thinking_off=False,
    ):
        self.thinking_off = thinking_off
        self.model_id, self.max_tokens = model_id, max_tokens
        self.sem = asyncio.Semaphore(concurrency)
        self.log, self.spend, self.final_error = log, spend, final_error
        self.api_retries = 0
        self.cwd = _empty_folder()

    async def __call__(self, system, user, schema, ctx, max_tokens=None):
        delay, tries, errors = 5.0, 0, []
        while True:
            async with self.sem:
                if self.spend is not None:
                    self.spend.check()
                try:
                    got = await one_call(
                        self.model_id,
                        system,
                        user,
                        schema=schema,
                        max_tokens=max_tokens or self.max_tokens,
                        cwd=self.cwd,
                        thinking_off=self.thinking_off,
                    )
                except CallFailed as e:
                    raise self.final_error("claude_code_" + e.why, e.detail) from None
            usage = got.get("usage") or {}
            if self.spend is not None and usage:
                # Counted also for a failed call: what it used came off the same limits
                self.spend.add(
                    self.model_id,
                    usage,
                    {"arm": ctx["arm"], "run": ctx["run"], "position": ctx["position"]},
                )
            if not got.get("is_error"):
                break
            if _busy(got) and tries < BUSY_TRIES:
                tries += 1
                self.api_retries += 1
                errors.append(f"busy:{got.get('api_error_status')}")
                self.log(f"api-retry {ctx} busy try={tries} {str(got.get('result'))[:160]}")
                await asyncio.sleep(delay + random.random() * delay)
                delay = min(delay * 1.7, 120.0)
                continue
            raise self.final_error(
                f"claude_code_{got.get('subtype') or 'error'}", str(got.get("result"))[:400]
            )
        structured = got.get("structured_output")
        raw = json.dumps(structured, ensure_ascii=False) if structured is not None else (
            got.get("result") or ""
        )
        stop = got.get("stop_reason")
        if structured is not None and stop in ("tool_use", "end_turn", None):
            # The structured reply comes through a tool of Claude Code's own, so the API's stop
            # reason is tool_use; to the collector that is a reply that ended as it should
            stop = "end_turn"
        details = usage.get("output_tokens_details") or {}
        models = list((got.get("modelUsage") or {}).keys())
        return dict(
            raw=raw,
            thinking="",  # not printed by claude -p; the token count is in the usage
            n_thinking_blocks=1 if details.get("thinking_tokens") else 0,
            stop_reason=stop,
            request_id=got.get("session_id"),
            served_model=models[0] if len(models) == 1 else ",".join(models),
            api_errors=errors,
            usage={
                "in": usage.get("input_tokens"),
                "out": usage.get("output_tokens"),
                "cache_write": usage.get("cache_creation_input_tokens"),
                "cache_read": usage.get("cache_read_input_tokens"),
                "thinking": details.get("thinking_tokens"),
                "api_calls": len(usage.get("iterations") or []) or None,
                "via": "claude-code",
            },
        )


async def overhead(model: str) -> dict[str, Any]:
    """What Claude Code adds to a call: the prompt tokens of a call whose system prompt and message
    are one word each, without and with a small reply schema."""
    schema = {
        "type": "object",
        "properties": {"word": {"type": "string"}},
        "required": ["word"],
        "additionalProperties": False,
    }
    out = {}
    for name, s in (("plain", None), ("with_schema", schema)):
        got = await one_call(model, "Test.", "Hi", schema=s)
        u = got.get("usage") or {}
        out[name] = (
            (u.get("input_tokens") or 0)
            + (u.get("cache_creation_input_tokens") or 0)
            + (u.get("cache_read_input_tokens") or 0)
        )
    return out


# ---------------------------------------------------------------------------------------------
# One session per seat (the experiments that run through harness.Client)
# ---------------------------------------------------------------------------------------------


class _Message:
    def __init__(self, reply: dict[str, Any]) -> None:
        self.reply = reply

    def model_dump(self) -> dict[str, Any]:
        return self.reply


class _Stream:
    def __init__(self, coro: Any) -> None:
        self.coro = coro

    async def __aenter__(self) -> "_Stream":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self.coro is not None:
            self.coro.close()

    async def get_final_message(self) -> _Message:
        coro, self.coro = self.coro, None
        return _Message(await coro)


class _Session:
    """One seat's Claude Code session."""

    def __init__(self, key: Any, body: dict[str, Any], turn_log: str | None) -> None:
        import claude_agent_sdk as sdk

        self.sdk = sdk
        self.key, self.turn_log = key, turn_log
        self.model = body["model"]
        self.events: asyncio.Queue[tuple[Any, ...]] = asyncio.Queue()
        self.seen = asyncio.Condition()
        self.texts: list[dict[str, Any]] = []  # text blocks not yet handed to the harness
        self.calls_seen: list[dict[str, Any]] = []  # tool_use blocks not yet matched to a call
        self.usages: list[dict[str, Any]] = []  # of finished API replies, not yet handed over
        self.open_usage: dict[str, Any] | None = None  # of the API reply now streaming
        self.waiting: dict[str, asyncio.Future[dict[str, Any]]] = {}  # tool_use id -> its answer
        self.thinking_blocks = 0
        self.n = 0
        self.last_message: str | None = None  # the API reply that held the call last carried out
        self.refused = 0  # calls refused because their reply's first call was carried out

        def handler(name: str) -> Any:
            async def run(args: dict[str, Any]) -> dict[str, Any]:
                answer: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
                await self.events.put(("call", name, args, answer))
                return await answer

            return run

        tools = [
            sdk.tool(t["name"], t["description"], t["input_schema"])(handler(t["name"]))
            for t in body.get("tools") or []
        ]
        self.client = sdk.ClaudeSDKClient(
            sdk.ClaudeAgentOptions(
                model=self.model,
                system_prompt=body.get("system") or "",
                tools=[],  # none of Claude Code's own
                mcp_servers={SERVER: sdk.create_sdk_mcp_server(SERVER, tools=tools)},
                strict_mcp_config=True,
                allowed_tools=[f"mcp__{SERVER}__{t['name']}" for t in body.get("tools") or []],
                setting_sources=[],
                include_partial_messages=True,  # for each API reply's own usage block
                cwd=_empty_folder(),
                env={
                    "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(body.get("max_tokens") or 32000),
                    "ENABLE_TOOL_SEARCH": "false",  # the tools are in the prompt, as on the API
                    "MCP_TOOL_TIMEOUT": TOOL_WAIT_MS,
                },
                extra_args={"disable-slash-commands": None},
            )
        )
        self.pump: asyncio.Task[None] | None = None

    async def start(self) -> None:
        await self.client.connect()
        self.pump = asyncio.create_task(self._pump())

    async def _pump(self) -> None:
        sdk = self.sdk
        try:
            async for m in self.client.receive_messages():
                async with self.seen:
                    if isinstance(m, sdk.types.StreamEvent):
                        if m.parent_tool_use_id:
                            continue
                        ev = m.event or {}
                        kind = ev.get("type")
                        if kind == "message_start":
                            self.open_usage = dict((ev.get("message") or {}).get("usage") or {})
                        elif kind == "message_delta" and self.open_usage is not None:
                            self.open_usage.update(
                                {k: v for k, v in (ev.get("usage") or {}).items() if v is not None}
                            )
                        elif kind == "message_stop" and self.open_usage is not None:
                            self.usages.append(self.open_usage)
                            self.open_usage = None
                    elif isinstance(m, sdk.AssistantMessage):
                        for b in m.content:
                            if isinstance(b, sdk.TextBlock):
                                if b.text.strip():
                                    self.texts.append({"type": "text", "text": b.text})
                            elif isinstance(b, sdk.ToolUseBlock):
                                self.calls_seen.append(
                                    {
                                        "id": b.id,
                                        "name": b.name,
                                        "input": b.input,
                                        "message": m.message_id,
                                    }
                                )
                            elif isinstance(b, sdk.ThinkingBlock):
                                self.thinking_blocks += 1
                    elif isinstance(m, sdk.ResultMessage):
                        await self.events.put(("end", m))
                    self.seen.notify_all()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            await self.events.put(("error", e))

    def _take(self, name: str) -> dict[str, Any] | None:
        full = f"mcp__{SERVER}__{name}"
        for i, c in enumerate(self.calls_seen):
            if c["name"] in (full, name):
                return self.calls_seen.pop(i)
        return None

    def _usage(self) -> dict[str, Any]:
        total: dict[str, Any] = {"input_tokens": 0, "output_tokens": 0}
        for u in self.usages:
            _add_usage(total, u)
        total["api_calls"] = len(self.usages)
        self.usages = []
        return total

    def _reply(self, content: list[dict[str, Any]], stop: str) -> dict[str, Any]:
        self.n += 1
        return {
            "id": f"msg_claude_code_{self.n}",
            "type": "message",
            "role": "assistant",
            "model": self.model,
            "content": content,
            "stop_reason": stop,
            "stop_sequence": None,
            "usage": self._usage(),
        }

    async def send(self, body: dict[str, Any]) -> dict[str, Any]:
        last = (body.get("messages") or [{}])[-1]
        blocks = last.get("content") if last.get("role") == "user" else []
        if isinstance(blocks, str):
            blocks = [{"type": "text", "text": blocks}]
        answered = False
        for b in blocks or []:
            if b.get("type") == "tool_result" and b.get("tool_use_id") in self.waiting:
                content = b.get("content")
                if isinstance(content, str):
                    content = [{"type": "text", "text": content}]
                self.waiting.pop(b["tool_use_id"]).set_result(
                    {"content": content or [], "is_error": bool(b.get("is_error"))}
                )
                answered = True
        if not answered:
            if self.waiting:
                raise RuntimeError(
                    "a tool call of this session is waiting for its result, and the request "
                    "does not hold one"
                )
            text = "\n".join(b.get("text", "") for b in blocks or [] if b.get("type") == "text")
            await self.client.query(text)
        while True:
            item = await self.events.get()
            if item[0] == "error":
                raise item[1]
            if item[0] == "end":
                result = item[1]
                self._log_turn(result)
                if result.is_error:
                    raise RuntimeError(
                        f"claude code: {result.subtype}: {str(result.result)[:300]} "
                        f"(status {result.api_error_status})"
                    )
                async with self.seen:
                    content, self.texts = self.texts, []
                    stop = "max_tokens" if result.stop_reason == "max_tokens" else "end_turn"
                    return self._reply(content, stop)
            _, name, args, answer = item

            def ready() -> bool:
                return self.open_usage is None and any(
                    c["name"] in (name, f"mcp__{SERVER}__{name}") for c in self.calls_seen
                )

            async with self.seen:
                try:
                    await asyncio.wait_for(self.seen.wait_for(ready), 30.0)
                except asyncio.TimeoutError:
                    pass
                seen = self._take(name) or {
                    "id": f"toolu_unseen_{self.n}",
                    "input": args,
                    "message": None,
                }
                if seen["message"] is not None and seen["message"] == self.last_message:
                    # A further call in the reply whose first call was carried out. The API run
                    # asks for one call a reply (disable_parallel_tool_use); Claude Code cannot,
                    # so the rest are refused here and never reach the world.
                    self.refused += 1
                    answer.set_result(
                        {"content": [{"type": "text", "text": ONE_CALL}], "is_error": True}
                    )
                    continue
                self.last_message = seen["message"]
                self.waiting[seen["id"]] = answer
                content, self.texts = self.texts, []
                content.append(
                    {"type": "tool_use", "id": seen["id"], "name": name, "input": seen["input"]}
                )
                return self._reply(content, "tool_use")

    def _log_turn(self, result: Any) -> None:
        """Claude Code's own totals for the turn that just ended, to check the ledger against."""
        if not self.turn_log:
            return
        row = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "episode": self.key[0],
            "seat": self.key[1],
            "session": result.session_id,
            "num_turns": result.num_turns,
            "calls_refused_so_far": self.refused,
            "is_error": result.is_error,
            "stop_reason": result.stop_reason,
            # Both are running totals for the session
            "total_cost_usd": result.total_cost_usd,
            "model_usage": result.model_usage,
            "usage": result.usage,
        }
        with open(self.turn_log, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    async def close(self) -> None:
        # Stop the model first: a call that is still waiting would otherwise be answered into a
        # session that is going away
        try:
            if self.waiting:
                await asyncio.wait_for(self.client.interrupt(), 5.0)
        except Exception:  # noqa: BLE001
            pass
        for answer in self.waiting.values():
            if not answer.done():
                answer.set_result(
                    {"content": [{"type": "text", "text": "The run has ended."}], "is_error": True}
                )
        self.waiting = {}
        if self.pump is not None:
            self.pump.cancel()
        try:
            await asyncio.wait_for(self.client.disconnect(), 10.0)
        except Exception:  # noqa: BLE001
            pass


class _Messages:
    def __init__(self, owner: "SessionSDK") -> None:
        self.owner = owner

    def stream(self, **kwargs: Any) -> _Stream:
        return _Stream(self.owner.send(kwargs))


class SessionSDK:
    """Has the one method of the SDK client that harness.Client uses: messages.stream()."""

    def __init__(self, turn_log: str | None = None) -> None:
        self.messages = _Messages(self)
        self.turn_log = turn_log
        self.sessions: dict[Any, _Session] = {}
        self.closing: set[asyncio.Task[None]] = set()

    async def send(self, body: dict[str, Any]) -> dict[str, Any]:
        meta = CURRENT_META.get()
        key = (meta.get("episode"), meta.get("seat"))
        if None in key:
            raise RuntimeError("the request does not say which episode and seat it is for")
        session = self.sessions.get(key)
        if session is None:
            session = self.sessions[key] = _Session(key, body, self.turn_log)
            await session.start()
        return await session.send(body)

    def forget(self, episode: Any) -> None:
        """An episode has ended: close its sessions."""
        for key in [k for k in self.sessions if k[0] == episode]:
            task = asyncio.ensure_future(self.sessions.pop(key).close())
            self.closing.add(task)
            task.add_done_callback(self.closing.discard)

    async def aclose(self) -> None:
        for key in list(self.sessions):
            await self.sessions.pop(key).close()
        if self.closing:
            await asyncio.gather(*self.closing, return_exceptions=True)
