"""Loads the existing resume agent (fde-field-kit/agent/pipeline.py) without editing it.

The demo reuses its data models and its deterministic redaction step. It does not reuse the agent's
own Gemini calls, because the demo sends prompts through a swappable provider (providers.py).
"""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT_FILE = os.path.join(ROOT, "fde-field-kit", "agent", "pipeline.py")

_spec = importlib.util.spec_from_file_location("gc_resume_agent", AGENT_FILE)
agent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent)

Extraction = agent.Extraction
Screening = agent.Screening
SkillCheck = agent.SkillCheck
redact = agent.redact
