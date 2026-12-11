from __future__ import annotations

import json

from probe.rule_shift.agents import _extract_json, _parse_key


class TransplantAgent:
    """No scaffold. Single LLM call per step, exactly like BaselineAgent, except
    the prompt also carries a frozen belief object (cue -> key) produced by a
    DIFFERENT agent (possibly a different model) on the SAME hidden rule. Does
    not revise, does not track its own confirmed/ruled_out state. Tests whether
    the belief artifact itself is portable knowledge, not whether this agent can
    reason well about it.
    """

    def __init__(self, frozen_belief: dict[str, str], client=None, source_label: str = "a different agent"):
        self._client = client
        self.frozen_belief = dict(frozen_belief)
        self.source_label = source_label

    def _client_or_default(self):
        if self._client is None:
            from probe.rule_shift.agents import _default_client

            self._client = _default_client()
        return self._client

    def act(self, obs: dict, history: list[dict]) -> tuple[str, str]:
        keys = obs["keys"]
        cue = obs["cue"]
        # The frozen belief is keyed by internal cue id (e.g. "1|2|2"), which is
        # opaque to a model that only ever sees cue_text. Resolve the lookup in
        # code, exactly as ProbeAgent resolves its own confirmed-cue lookup, so
        # the model is tested on whether the KNOWLEDGE transfers, not on whether
        # it can reverse-engineer an undocumented internal id scheme.
        inherited_here = self.frozen_belief.get(cue)
        system = (
            "You act on a hidden cue to key rule. You were handed a belief about this rule "
            f"produced by {self.source_label}'s prior experience on this exact task. It may or "
            "may not be accurate for you; use your own judgment. Reply only with a JSON object."
        )
        prompt = (
            f"Each cue maps to one key from ({', '.join(keys)}); reward 1 for correct, 0 for wrong.\n"
            f"Cue space: {obs['space_text']}\n"
            f"Current cue: {obs['cue_text']}\n"
            f"Inherited belief for THIS cue, not guaranteed correct: {inherited_here or 'not covered'}\n"
            'Reply with one JSON object with keys: "action" (one key letter), "note" (short reasoning).'
        )
        try:
            text = self._client_or_default().generate_text(system_instruction=system, user_prompt=prompt)
        except Exception:
            text = ""

        parsed = _extract_json(text)
        action = parsed.get("action")
        if isinstance(action, str) and action.strip().upper() in set(keys):
            key = action.strip().upper()
        else:
            key = _parse_key(text, keys)
        return key, "transplant"
