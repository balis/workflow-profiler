"""Tracing for Workflow Profiler agent using LangChain callbacks."""

import sys
from typing import Any, Optional, Union
from pathlib import Path
from datetime import datetime

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from langchain_core.messages import BaseMessage


class VerboseCallbackHandler(BaseCallbackHandler):
    """
    Callback handler that logs verbose output for all LLM interactions.
    """

    def __init__(self, output_file: Optional[Path] = None, print_to_stdout: bool = True):
        self.output_file = output_file
        self.print_to_stdout = print_to_stdout
        self._file_handle = None
        self._current_context: str = ""
        if output_file:
            self._file_handle = open(output_file, "w")

    def set_context(self, context: str) -> None:
        """Set the current context (phase/operation) for logging."""
        self._current_context = context

    def clear_context(self) -> None:
        """Clear the current context."""
        self._current_context = ""

    def _log(self, message: str):
        """Write to file and optionally to stdout."""
        if self.print_to_stdout:
            print(message)
        if self._file_handle:
            self._file_handle.write(message + "\n")
            self._file_handle.flush()

    def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        **kwargs: Any,
    ) -> None:
        """Called when LLM starts."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        model = serialized.get("kwargs", {}).get("model", "unknown")
        context = f" [{self._current_context}]" if self._current_context else ""

        self._log(f"\n{'='*70}")
        self._log(f"[{timestamp}] LLM CALL{context}")
        self._log(f"{'='*70}")
        self._log(f"Model: {model}")

        for i, prompt in enumerate(prompts):
            self._log(f"\n--- Prompt {i+1} ({len(prompt)} chars) ---")
            # Show first 1500 chars and last 500 chars if too long
            if len(prompt) > 2500:
                self._log(prompt[:1500])
                self._log(f"\n... ({len(prompt) - 2000} chars omitted) ...\n")
                self._log(prompt[-500:])
            else:
                self._log(prompt)

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        **kwargs: Any,
    ) -> None:
        """Called when chat model starts."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        model = serialized.get("kwargs", {}).get("model", "unknown")
        context = f" [{self._current_context}]" if self._current_context else ""

        self._log(f"\n{'='*70}")
        self._log(f"[{timestamp}] LLM CALL (Chat){context}")
        self._log(f"{'='*70}")
        self._log(f"Model: {model}")

        for batch_idx, message_list in enumerate(messages):
            for msg in message_list:
                msg_type = msg.__class__.__name__
                content = msg.content if hasattr(msg, 'content') else str(msg)

                self._log(f"\n--- {msg_type} ({len(content)} chars) ---")
                if len(content) > 2500:
                    self._log(content[:1500])
                    self._log(f"\n... ({len(content) - 2000} chars omitted) ...\n")
                    self._log(content[-500:])
                else:
                    self._log(content)

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """Called when LLM ends."""
        timestamp = datetime.now().strftime("%H:%M:%S")

        self._log(f"\n[{timestamp}] LLM RESPONSE")
        self._log("-" * 70)

        for generation_list in response.generations:
            for generation in generation_list:
                text = generation.text if hasattr(generation, 'text') else str(generation)
                self._log(f"({len(text)} chars)")
                if len(text) > 3000:
                    self._log(text[:2000])
                    self._log(f"\n... ({len(text) - 2500} chars omitted) ...\n")
                    self._log(text[-500:])
                else:
                    self._log(text)

        if response.llm_output:
            usage = response.llm_output.get("usage", {})
            if usage:
                self._log(f"\nTokens: input={usage.get('input_tokens', '?')}, output={usage.get('output_tokens', '?')}")

    def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        """Called when LLM errors."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log(f"\n[{timestamp}] LLM ERROR: {error}")

    def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        **kwargs: Any,
    ) -> None:
        """Called when tool starts."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        tool_name = serialized.get("name", "unknown")
        self._log(f"\n[{timestamp}] TOOL: {tool_name}")
        self._log(f"  Input: {input_str[:200]}..." if len(input_str) > 200 else f"  Input: {input_str}")

    def on_tool_end(self, output: str, **kwargs: Any) -> None:
        """Called when tool ends."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log(f"[{timestamp}] TOOL RESULT: {output[:500]}..." if len(output) > 500 else f"[{timestamp}] TOOL RESULT: {output}")

    def close(self):
        """Close file handle if open."""
        if self._file_handle:
            self._file_handle.close()


# Global callback handler
_callback_handler: Optional[VerboseCallbackHandler] = None


def get_callbacks() -> list:
    """Get list of active callbacks."""
    if _callback_handler:
        return [_callback_handler]
    return []


def set_trace_context(context: str) -> None:
    """Set the current context for trace logging (e.g., 'describe/workflow_analysis')."""
    if _callback_handler:
        _callback_handler.set_context(context)


def clear_trace_context() -> None:
    """Clear the current trace context."""
    if _callback_handler:
        _callback_handler.clear_context()


def enable_tracing(output_file: Optional[Path] = None, print_to_stdout: bool = True) -> VerboseCallbackHandler:
    """Enable verbose tracing."""
    global _callback_handler
    _callback_handler = VerboseCallbackHandler(output_file, print_to_stdout)
    return _callback_handler


def disable_tracing():
    """Disable tracing."""
    global _callback_handler
    if _callback_handler:
        _callback_handler.close()
    _callback_handler = None


# Compatibility functions for the old API
def get_tracer():
    """Get a dummy tracer for compatibility."""
    return _DummyTracer()


class _DummyTracer:
    """Dummy tracer that does nothing - for compatibility."""
    def trace_phase(self, *args, **kwargs): pass
    def trace_llm_call(self, *args, **kwargs): pass
    def trace_llm_response(self, *args, **kwargs): pass
    def trace_llm_error(self, *args, **kwargs): pass
    def trace_web_search(self, *args, **kwargs): pass
    def trace_web_results(self, *args, **kwargs): pass
    def trace_material_analysis(self, *args, **kwargs): pass
    def trace_kb_lookup(self, *args, **kwargs): pass
    def trace_evidence(self, *args, **kwargs): pass
    def trace_synthesis(self, *args, **kwargs): pass
    def trace_verification(self, *args, **kwargs): pass
    def trace_recommendation(self, *args, **kwargs): pass
