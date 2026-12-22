"""Describe every trusted effect as data, for generators that must not read Python.

The manifest is read off the declarations Clauz3 itself uses: ``@performs``
events, ``@effect`` fluent updates, and ``requires``/``ensures`` predicates,
plus the ports from ``cli_tool``. Predicates are exported as the source text of
their Python expression, over the effect's parameters and ``result``; helper
functions they call are defined once, under ``predicates``.
"""

import ast
import dataclasses
import importlib
import inspect
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import clauz3
from clauz3.events import PERFORMS_ATTRIBUTE, Event
from clauz3.fluent import Fluent
from clauz3.libraries.layout import trusted_dirs
from deal.introspection import Contract, Ensure, Post, Pre, get_contracts

from cz3tools.biocore.trusted.events import Operation
from cz3tools.biocore.trusted.ports import TOOL_ATTRIBUTE, CliTool, Port

SCHEMA_VERSION = 1
FILESYSTEM_EVENTS = "cz3tools.filesystem.trusted.events"

Json = dict[str, Any]


def stdlib_roots() -> list[Path]:
    """Import roots of the libraries bundled with Clauz3, e.g. filesystem."""
    stdlib = Path(clauz3.__file__).parent / "stdlib"
    return sorted(path.parent for path in stdlib.glob("*/cz3tools"))


def build(root: Path) -> Json:
    """The manifest of every library under ``root/cz3tools``."""
    for path in (*stdlib_roots(), root.resolve()):
        if str(path) not in sys.path:
            sys.path.append(str(path))
    effects: list[Json] = []
    predicates: dict[str, Json] = {}
    for trusted in trusted_dirs(root / "cz3tools"):
        if (trusted / "effects.py").is_file():
            name = ".".join(trusted.relative_to(root).parts) + ".effects"
            entries = module_effects(name)
            effects += entries
            predicates |= helpers(importlib.import_module(name), entries)
    return {
        "schema_version": SCHEMA_VERSION,
        "effects": effects,
        "predicates": predicates,
    }


def helpers(module: ModuleType, entries: list[Json]) -> dict[str, Json]:
    """The functions that conditions in ``entries`` call, by name.

    Each must be a single ``return`` of an expression.
    """
    called = {
        node.func.id
        for entry in entries
        for condition in (*entry["requires"], *entry["ensures"])
        for node in ast.walk(ast.parse(condition["expression"], mode="eval"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    found = {}
    for name in sorted(called & set(vars(module))):
        definition = ast.parse(inspect.getsource(vars(module)[name])).body[0]
        assert isinstance(definition, ast.FunctionDef)  # noqa: S101
        body = definition.body[-1]
        if not isinstance(body, ast.Return) or body.value is None:
            raise ValueError(f"{name} is not a single returned expression")
        found[name] = {
            "parameters": [argument.arg for argument in definition.args.args],
            "expression": ast.unparse(body.value),
        }
    return found


def module_effects(module_name: str) -> list[Json]:
    """Every public function defined in an ``effects`` module, in source order.

    ``@clauz3.trusted`` leaves no mark at run time, so a public function without
    ``@performs`` raises instead of being left out unnoticed.
    """
    module = importlib.import_module(module_name)
    functions = [
        value
        for value in vars(module).values()
        if inspect.isfunction(value)
        and value.__module__ == module_name
        and not value.__name__.startswith("_")
    ]
    silent = [f.__name__ for f in functions if not hasattr(f, PERFORMS_ATTRIBUTE)]
    if silent:
        raise ValueError(f"{module_name}: no @performs on {silent}")
    fluents = [value for value in vars(module).values() if isinstance(value, Fluent)]
    return [describe(function, fluents) for function in functions]


def describe(function: Callable[..., Any], fluents: list[Fluent]) -> Json:
    """One effect as data. Raises if its ports and filesystem events disagree."""
    events: tuple[Event, ...] = getattr(function, PERFORMS_ATTRIBUTE)
    signature = inspect.signature(function)
    footprint = list(_footprint(events))
    tool: CliTool | None = getattr(function, TOOL_ATTRIBUTE, None)
    if tool is not None:
        _check_ports(function.__name__, tool, footprint)
    return {
        "name": function.__name__,
        "module": function.__module__,
        "summary": (inspect.getdoc(function) or "").partition("\n")[0],
        "parameters": [
            {"name": p.name, "type": _type(p.annotation)}
            for p in signature.parameters.values()
        ],
        "returns": _type(signature.return_annotation),
        "operations": [
            {"name": type(event).__name__, "edam": event.edam}
            for event in events
            if isinstance(event, Operation)
        ],
        "image": dataclasses.asdict(tool.image) if tool else None,
        "inputs": _ports(tool.inputs) if tool else [],
        "outputs": _ports(tool.outputs) if tool else [],
        "footprint": footprint,
        "events": [_event(event) for event in events],
        "requires": _predicates(function, "requires", (Pre,)),
        "ensures": _predicates(function, "ensures", (Post, Ensure)),
        "state": [
            {
                "fluent": fluent.name,
                "key": _value(update.key),
                "value": _value(update.value),
            }
            for fluent in fluents
            for update in fluent._effects.get(function.__name__, [])
        ],
    }


def _type(annotation: object) -> str:
    if isinstance(annotation, str):
        return annotation
    return "None" if annotation is None else inspect.formatannotation(annotation)


def _value(value: Any) -> Json:
    """A parameter reference or a constant, told apart explicitly."""
    if isinstance(value, (str, int, bool)):
        return {"constant": value}
    return {"parameter": value.name}


def _event(event: Event) -> Json:
    """An event's class and bases, the parameters it carries, and its constants."""
    cls = type(event)
    fields = {field.name for field in dataclasses.fields(event)}
    constants = {
        name: getattr(cls, name)
        for name in ("service", "kind", "tool", "edam")
        if name not in fields and hasattr(cls, name)
    }
    lineage = cls.__mro__[: cls.__mro__.index(Event)]
    return {
        "types": [f"{base.__module__}.{base.__qualname__}" for base in lineage],
        "fields": {name: getattr(event, name).name for name in sorted(fields)},
        "constants": constants,
    }


def _footprint(events: tuple[Event, ...]) -> Iterator[Json]:
    """The filesystem events: which parameter's path is read or written."""
    for event in events:
        lineage = [c for c in type(event).__mro__ if c.__module__ == FILESYSTEM_EVENTS]
        if lineage:
            names = {c.__name__ for c in lineage}
            yield {
                "access": "write" if "Write" in names else "read",
                "event": lineage[0].__name__,
                "parameter": getattr(event, "path").name,  # noqa: B009
            }


def _ports(ports: Any) -> list[Json]:
    items: list[tuple[str, Port]] = list(ports.items())
    return [{"parameter": name, **dataclasses.asdict(port)} for name, port in items]


def _check_ports(name: str, tool: CliTool, footprint: list[Json]) -> None:
    for access, ports in (("read", tool.inputs), ("write", tool.outputs)):
        declared = {f["parameter"] for f in footprint if f["access"] == access}
        if declared != set(ports):
            raise ValueError(
                f"{name}: {access} events cover {sorted(declared)} but the ports "
                f"are {sorted(ports)}"
            )


def _predicates(
    function: Callable[..., Any], decorator: str, kinds: tuple[type[Contract], ...]
) -> list[Json]:
    """The predicates given to ``@clauz3.<decorator>``, in source order.

    Messages come from the run-time contracts, expressions from the lambdas in
    the decorators: deal's own ``source`` text keeps the arguments that follow a
    lambda on the same line.
    """
    # deal lists contracts innermost first.
    contracts = [c for c in get_contracts(function) if isinstance(c, kinds)][::-1]
    bodies = _lambda_bodies(inspect.getsource(function), decorator)
    return [
        {"expression": body, "message": contract.message}
        for body, contract in zip(bodies, contracts, strict=True)
    ]


def _lambda_bodies(source: str, decorator: str) -> list[str]:
    """The body of the lambda passed to each ``@clauz3.<decorator>(...)``.

    >>> source = '''
    ... @clauz3.requires(lambda n: n > 0, message="n, (positive)")
    ... def f(n): pass
    ... '''
    >>> _lambda_bodies(source, "requires")
    ['n > 0']
    """
    [definition] = ast.parse(source).body
    assert isinstance(definition, ast.FunctionDef)  # noqa: S101
    bodies = []
    for node in definition.decorator_list:
        match node:
            case ast.Call(
                func=ast.Attribute(attr=name), args=[ast.Lambda(body=body)]
            ) if name == decorator:
                bodies.append(ast.unparse(body))
    return bodies
