"""Just enough of Moonraker to run one of our components in a test: events, tasks, Klipper's answers."""

import asyncio
import enum
import importlib.util
import sys
import types
from pathlib import Path

PARTS = Path(__file__).resolve().parents[2] / "moonraker/components"


class RequestType(enum.Flag):
    GET, POST = 1, 2


def load(name):
    """the component as part of a package, because it imports from Moonraker"""
    for p in ("mr", "mr.components"):
        sys.modules.setdefault(p, types.ModuleType(p)).__path__ = []
    common = types.ModuleType("mr.common")
    common.RequestType = RequestType
    sys.modules["mr.common"] = common
    spec = importlib.util.spec_from_file_location(
        f"mr.components.{name}", PARTS / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Server:
    """Server, event loop, database, configuration and klippy_apis in one"""

    error = RuntimeError

    def __init__(self, **options):
        self.options, self.events, self.parts = options, {}, {}
        self.running = True
        self.tasks = []

    def get_server(self):
        return self

    get_event_loop = get_server

    def get(self, option, default=None):
        return self.options.get(option, default)

    def load_template(self, option, default=""):
        value = self.options.get(option, default)
        return types.SimpleNamespace(render=lambda: value)

    def lookup_component(self, name, default=None):
        return self.parts.get(name, self)

    def load_component(self, config, name):
        return types.SimpleNamespace(est=None, known={})

    def register_endpoint(self, *a):
        pass

    def register_event_handler(self, name, fn):
        self.events[name] = fn

    def is_running(self):
        return self.running

    # event loop
    def create_task(self, coro):
        self.tasks.append(asyncio.get_running_loop().create_task(coro))
        return self.tasks[-1]

    async def run_in_thread(self, fn, *a):
        return await asyncio.get_running_loop().run_in_executor(None, fn, *a)

    def get_loop_time(self):
        return asyncio.get_running_loop().time()

    def register_timer(self, fn):
        return types.SimpleNamespace(start=lambda delay=0.0: None)

    # database
    def insert_item(self, *a):
        pass

    async def get_item(self, space, key, default=None):
        return default
