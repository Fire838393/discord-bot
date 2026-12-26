"""Pure setup helpers; deliberately independent of discord.py for unit testing."""
from __future__ import annotations
import copy
import unicodedata
import asyncio

STAFF_CHANNELS = {"staff-chat", "mod-log", "team-chat"}
ANNOUNCEMENT_CHANNELS = {"rules", "announcements"}

def normalize_channel_name(raw: str) -> str:
    """Keep Unicode letters/numbers (including Hebrew), spaces become hyphens."""
    value = unicodedata.normalize("NFKC", raw).strip().replace(" ", "-")
    out = []
    for char in value:
        category = unicodedata.category(char)
        if char in "_-" or category[0] in {"L", "N"}:
            out.append(char)
    return "".join(out)[:90].strip("-_")

def role_permission_flags(role_name: str) -> frozenset[str]:
    """Setup-created labels are access groups, never privileged Discord roles."""
    return frozenset()

def _merged(existing, factory, **changes):
    value = copy.deepcopy(existing) if existing is not None else factory()
    for key, flag in changes.items():
        setattr(value, key, flag)
    return value

def build_channel_overwrites(existing_overwrites, everyone_role, staff_roles, bot_member, channel_name, factory):
    """Merge only the exact ACL flags this builder owns; preserve every other ACL.

    Private existing rules/announcements stay private because view_channel is never
    changed for @everyone. Staff roles can view/post; @everyone cannot post.
    """
    result = dict(existing_overwrites or {})
    key = channel_name.casefold()
    if key in STAFF_CHANNELS:
        result[everyone_role] = _merged(result.get(everyone_role), factory, view_channel=False)
        for role in list(staff_roles) + ([bot_member] if bot_member is not None else []):
            result[role] = _merged(result.get(role), factory, view_channel=True, send_messages=True, read_message_history=True)
    elif key in ANNOUNCEMENT_CHANNELS:
        # Do not set view_channel: a pre-existing private channel remains private.
        result[everyone_role] = _merged(result.get(everyone_role), factory, send_messages=False, read_message_history=True)
        for role in list(staff_roles) + ([bot_member] if bot_member is not None else []):
            result[role] = _merged(result.get(role), factory, view_channel=True, send_messages=True, read_message_history=True)
    return result

async def acquire_setup_lock(locks: dict, guild_id: int):
    """Acquire a per-guild lock without waiting behind another setup.

    Returns the acquired lock, or None when a setup is already running. The
    lock is acquired before the caller performs any network await.
    """
    lock = locks.setdefault(guild_id, asyncio.Lock())
    if lock.locked():
        return None
    await lock.acquire()
    return lock
