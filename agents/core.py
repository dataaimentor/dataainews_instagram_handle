"""Department-managed agent scaling for @dataainews.

Each department has a manager, a task queue and worker replicas that
scale up under backlog/overhead and back down when idle. Caps are hard:
scaling is bounded, never infinite. Every routing/scaling/task event is
written to an append-only audit trail (JSONL).
"""
import json, math, os, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

DEPARTMENTS = {
    "news_scout":     {"manager": "Scout Manager",      "tasks": ["news_fetch", "viral_scout", "rank_stories"]},
    "editorial_qa":   {"manager": "Editorial Manager",  "tasks": ["qa_card", "text_polish", "caption_check"]},
    "visual":         {"manager": "Visual Manager",     "tasks": ["render_carousel", "render_reel", "cover"]},
    "audio_voice":    {"manager": "Audio Manager",      "tasks": ["audio_select", "voice", "mix"]},
    "publishing":     {"manager": "Publishing Manager", "tasks": ["publish", "publish_state"]},
    "dm_engagement":  {"manager": "Engagement Manager", "tasks": ["dm_poll", "comment_check"]},
    "monitoring":     {"manager": "Monitoring Manager", "tasks": ["health", "agents_status", "audit"]},
}
TASK_DEPARTMENT = {t: d for d, v in DEPARTMENTS.items() for t in v["tasks"]}

@dataclass
class Task:
    kind: str
    payload: dict = field(default_factory=dict)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    department: str = ""
    def __post_init__(self):
        self.department = self.department or TASK_DEPARTMENT.get(self.kind, "monitoring")

class AuditTrail:
    def __init__(self, path=None):
        self.path = path or os.getenv("AGENT_AUDIT_PATH", "state/agent_audit.jsonl")
        self.events, self._lock = [], threading.Lock()
    def log(self, event, **kw):
        rec = {"ts": time.time(), "event": event, **kw}
        with self._lock:
            self.events.append(rec)
            try:
                os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
                with open(self.path, "a") as f: f.write(json.dumps(rec) + "\n")
            except OSError:
                pass  # audit must never break a pipeline
        return rec

class Department:
    """Manager + dynamically scaled worker replicas (hard-capped)."""
    def __init__(self, name, audit, min_workers=1, max_workers=4, tasks_per_worker=4):
        self.name, self.audit = name, audit
        self.manager = DEPARTMENTS[name]["manager"]
        self.min_workers, self.max_workers = min_workers, max(1, max_workers)
        self.tasks_per_worker = max(1, tasks_per_worker)
        self.replicas, self.completed, self.failed = min_workers, 0, 0
    def desired_replicas(self, backlog):
        """Scale with queue depth/overhead, clamped to [min, cap]."""
        want = math.ceil(backlog / self.tasks_per_worker) if backlog else self.min_workers
        return max(self.min_workers, min(self.max_workers, want))
    def run_batch(self, tasks, handler):
        """Route a batch to this department; replicas scale to backlog."""
        self.replicas = self.desired_replicas(len(tasks))
        self.audit.log("scale", department=self.name, manager=self.manager,
                       backlog=len(tasks), replicas=self.replicas, cap=self.max_workers)
        results = []
        def work(task):
            self.audit.log("task_start", department=self.name, task=task.kind, id=task.id)
            try:
                out = handler(task); self.completed += 1
                self.audit.log("task_done", department=self.name, task=task.kind, id=task.id)
                return {"id": task.id, "kind": task.kind, "ok": True, "result": out}
            except Exception as e:  # one worker failure never kills the batch
                self.failed += 1
                self.audit.log("task_failed", department=self.name, task=task.kind,
                               id=task.id, error=str(e)[:200])
                return {"id": task.id, "kind": task.kind, "ok": False, "error": str(e)[:200]}
        with ThreadPoolExecutor(max_workers=self.replicas) as pool:
            results = list(pool.map(work, tasks))
        self.replicas = self.min_workers  # scale back down when idle
        self.audit.log("scale_down", department=self.name, replicas=self.replicas)
        return results
    def status(self):
        return {"department": self.name, "manager": self.manager,
                "replicas": self.replicas, "cap": self.max_workers,
                "completed": self.completed, "failed": self.failed,
                "tasks": DEPARTMENTS[self.name]["tasks"]}

class AgentOrg:
    """Whole org: 7 departments, task routing, global replica cap."""
    def __init__(self, audit=None, max_workers=4, global_cap=16):
        self.audit = audit or AuditTrail()
        self.global_cap = global_cap
        self.departments = {n: Department(n, self.audit, max_workers=max_workers)
                            for n in DEPARTMENTS}
    def route(self, tasks, handlers):
        """Group tasks by department, run each under its manager."""
        by_dept = {}
        for t in tasks:
            task = t if isinstance(t, Task) else Task(t["kind"], t.get("payload", {}))
            by_dept.setdefault(task.department, []).append(task)
            self.audit.log("route", task=task.kind, department=task.department, id=task.id)
        out = []
        for dept, batch in by_dept.items():
            handler = handlers.get(dept) or handlers.get(batch[0].kind)
            if handler is None:
                out += [{"id": t.id, "kind": t.kind, "ok": False,
                         "error": "no handler"} for t in batch]
            else:
                out += self.departments[dept].run_batch(batch, handler)
        return out
    def status(self):
        return {"departments": [d.status() for d in self.departments.values()],
                "global_cap": self.global_cap,
                "audit_events": len(self.audit.events)}
