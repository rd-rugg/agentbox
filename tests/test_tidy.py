"""agentbox-tidy's decisions (server/bin/agentbox-tidy): what counts as a leftover of an ended
session, which temporary folders go, and when a TypeScript checker is stopped. Pure functions
on made-up process lists; nothing is stopped or deleted."""
import importlib.machinery
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_loader = importlib.machinery.SourceFileLoader("agentbox_tidy", os.path.join(ROOT, "server/bin/agentbox-tidy"))
_spec = importlib.util.spec_from_loader("agentbox_tidy", _loader)
tidy = importlib.util.module_from_spec(_spec)
_loader.exec_module(tidy)

NOW = 1_800_000_000
LIVE_ID = "11111111-2222-3333-4444-555555555555"
ENDED_ID = "99999999-8888-7777-6666-555555555555"
LIVE = f"{tidy.TMP}/-home-me-work-myapp/{LIVE_ID}"
ENDED = f"{tidy.TMP}/-home-me-work-myapp-units-U7/{ENDED_ID}"


def proc(pid, ppid=1, comm="node", args=(), cwd="/home/me", files=(), age=3600, rss=50, swap=0, cpu=100):
    return {"pid": pid, "ppid": ppid, "comm": comm, "args": list(args), "cwd": cwd, "files": list(files),
            "start": NOW - age, "rss_mb": rss, "swap_mb": swap, "cpu": cpu}


CLAUDE = proc(10, ppid=9, comm="claude", args=["claude", "--continue"], files=[f"{LIVE}/tasks"])


class Sessions(unittest.TestCase):
    def test_a_session_is_running_while_claude_has_its_folder_open_or_names_it_or_writes_its_conversation(self):
        folders = {LIVE: NOW, ENDED: NOW}
        self.assertEqual(tidy.live_sessions([CLAUDE], folders, set()), {LIVE})
        resumed = proc(11, ppid=9, comm="claude", args=["claude", "--resume", ENDED_ID])
        self.assertEqual(tidy.live_sessions([resumed], folders, set()), {ENDED})
        self.assertEqual(tidy.live_sessions([], folders, {ENDED_ID}), {ENDED})


class Leftovers(unittest.TestCase):
    def test_an_orphan_running_from_an_ended_sessions_folder_is_a_leftover(self):
        orphan = proc(20, args=["node", f"{ENDED}/scratchpad/tools/browser.mjs"])
        self.assertEqual([p["pid"] for p in tidy.leftovers([CLAUDE, orphan], {LIVE}, NOW)], [20])

    def test_what_a_running_session_started_is_never_a_leftover(self):
        detached = proc(21, args=["node", f"{LIVE}/scratchpad/server.mjs"])           # setsid'd by a live session
        child = proc(22, ppid=10, args=["node", f"{ENDED}/x.mjs"])                     # still has its parent
        young = proc(23, args=["node", f"{ENDED}/x.mjs"], age=60)                      # within the grace period
        unrelated = proc(24, args=["node", "/home/me/work/myapp/server.js"])          # not from a session folder
        self.assertEqual(tidy.leftovers([CLAUDE, detached, child, young, unrelated], {LIVE}, NOW), [])

    def test_claude_itself_is_never_a_leftover(self):
        orphaned_claude = proc(25, comm="claude", args=["claude", "-p", "hi"], cwd=ENDED)
        self.assertEqual(tidy.leftovers([orphaned_claude], set(), NOW), [])


class Folders(unittest.TestCase):
    def test_an_ended_sessions_quiet_unused_folder_goes(self):
        folders = {LIVE: NOW - 86400, ENDED: NOW - 86400}
        self.assertEqual(tidy.stale_folders(folders, {LIVE}, [CLAUDE], NOW), [ENDED])

    def test_recent_or_used_folders_stay(self):
        self.assertEqual(tidy.stale_folders({ENDED: NOW - 600}, set(), [], NOW), [])
        user = proc(30, ppid=9, cwd=f"{ENDED}/scratchpad")
        self.assertEqual(tidy.stale_folders({ENDED: NOW - 86400}, set(), [user], NOW), [])

    def test_a_folder_whose_only_user_is_being_stopped_goes(self):
        orphan = proc(31, args=["node", f"{ENDED}/x.mjs"])
        self.assertEqual(tidy.stale_folders({ENDED: NOW - 86400}, set(), [orphan], NOW, {31}), [ENDED])


class Checkers(unittest.TestCase):
    TS = ["node", "/home/me/work/myapp/node_modules/typescript/lib/tsserver.js"]

    def test_a_big_idle_checker_stops_only_while_memory_is_short(self):
        checker = proc(40, ppid=39, args=self.TS, rss=1500, cpu=500)
        seen = {"40": [500, NOW - 3 * 3600]}
        self.assertEqual(tidy.idle_checkers([checker], dict(seen), 8000, 4000, NOW), [])       # plenty free
        self.assertEqual([p["pid"] for p in tidy.idle_checkers([checker], dict(seen), 8000, 1000, NOW)], [40])

    def test_a_checker_that_worked_recently_or_is_small_stays(self):
        busy = proc(41, ppid=39, args=self.TS, rss=1500, cpu=600)
        small = proc(42, ppid=39, args=self.TS, rss=300, cpu=500)
        seen = {"41": [500, NOW - 3 * 3600], "42": [500, NOW - 3 * 3600]}
        self.assertEqual(tidy.idle_checkers([busy, small], seen, 8000, 1000, NOW), [])
        self.assertEqual(seen["41"], [600, NOW])   # its idle time starts again

    def test_a_checker_seen_for_the_first_time_isnt_idle_yet(self):
        checker = proc(43, ppid=39, args=self.TS, rss=1500)
        self.assertEqual(tidy.idle_checkers([checker], {}, 8000, 1000, NOW), [])


if __name__ == "__main__":
    unittest.main()
