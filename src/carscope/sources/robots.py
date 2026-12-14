"""Minimal robots.txt matcher with the ``*`` and ``$`` wildcards.

The standard library parser treats ``*`` literally, but both marketplaces use
rules such as ``Disallow: */api/*``. This module implements the matching rules of
RFC 9309: pick the group for our agent (or ``*``), then the longest matching rule
wins, and ``Allow`` wins a tie.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class Rule:
    allow: bool
    pattern: str
    regex: re.Pattern[str]

    @classmethod
    def of(cls, allow: bool, pattern: str) -> Rule:
        anchored = pattern.endswith("$")
        body = pattern[:-1] if anchored else pattern
        escaped = ".*".join(re.escape(part) for part in body.split("*"))
        return cls(
            allow=allow, pattern=pattern, regex=re.compile(escaped + ("$" if anchored else ""))
        )


@dataclass(frozen=True, slots=True)
class RobotsPolicy:
    rules: tuple[Rule, ...]

    @classmethod
    def allow_all(cls) -> RobotsPolicy:
        return cls(rules=())

    @classmethod
    def deny_all(cls) -> RobotsPolicy:
        return cls(rules=(Rule.of(allow=False, pattern="/"),))

    @classmethod
    def parse(cls, text: str, agent: str) -> RobotsPolicy:
        """Return the rules of the most specific group that names ``agent`` (else ``*``)."""
        token = agent.split("/")[0].lower()
        groups: list[tuple[list[str], list[Rule]]] = []
        agents: list[str] = []
        rules: list[Rule] = []
        # A User-agent line after any rule line starts a new group, even when that rule
        # was an empty "Disallow:" that added nothing.
        in_rules = False
        for raw_line in text.splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            field, value = (part.strip() for part in line.split(":", 1))
            field = field.lower()
            if field == "user-agent":
                if in_rules:
                    groups.append((agents, rules))
                    agents, rules, in_rules = [], [], False
                # Match on the product token only: "CriteoBot/0.1" names "criteobot".
                agents.append(value.split("/")[0].strip().lower())
            elif field in {"allow", "disallow"} and agents:
                in_rules = True
                # An empty Disallow means "everything allowed": it adds no rule.
                if value:
                    rules.append(Rule.of(allow=field == "allow", pattern=value))
        if agents:
            groups.append((agents, rules))
        mine = [group_rules for names, group_rules in groups if token in names]
        if not mine:
            mine = [group_rules for names, group_rules in groups if "*" in names]
        return cls(rules=tuple(rule for group_rules in mine for rule in group_rules))

    def can_fetch(self, url: str) -> bool:
        parts = urlsplit(url)
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        best: Rule | None = None
        best_len = -1
        for rule in self.rules:
            if rule.regex.match(path) is None:
                continue
            length = len(rule.pattern)
            if length > best_len or (length == best_len and rule.allow):
                best, best_len = rule, length
        return best is None or best.allow
