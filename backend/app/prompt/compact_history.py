"""Extractive, request-local context selection. No generated memories."""
import re
from app.memory.models import MemoryMessage


def compact_history(history, command, budget=9000):
    if sum(len(item.content) for item in history) <= budget:
        return history
    recent_start = max(0, len(history) - 4)
    terms = set(re.findall(r"[a-z0-9]{2,}", command.casefold()))
    thai = re.sub(r"[^\u0E00-\u0E7F]", "", command)[:100]
    terms.update(thai[i:i+3] for i in range(max(0, len(thai)-2)))
    selected = {}
    remaining = budget
    for index in range(len(history)-1, recent_start-1, -1):
        text = history[index].content[:min(1400, remaining)]
        selected[index] = text
        remaining -= len(text)
    candidates = []
    for index, item in enumerate(history[:recent_start]):
        score = sum(term in item.content.casefold() for term in terms)
        constraint = item.role == "user" and bool(re.search(r"เป้าหมาย|จำไว้|ชอบ|ห้าม|ขอแก้|ไม่ใช่|หมายถึง|deadline|prefer", item.content, re.I))
        if score or constraint:
            candidates.append((score + 5 * constraint, index))
    for _, index in sorted(candidates, reverse=True)[:4]:
        if remaining <= 0:
            break
        selected[index] = history[index].content[:min(800, remaining)]
        remaining -= len(selected[index])
    return [MemoryMessage(role=history[index].role, content=text) for index, text in sorted(selected.items()) if text]
