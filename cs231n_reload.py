"""Keep IPython tracebacks in sync with saved CS231n source files."""

import linecache
import sys
from importlib.util import module_from_spec
from pathlib import Path

from IPython.extensions.autoreload import superreload


def _reload_source(module, path, source, old_objects):
    # Compile the bytes we compared, even for equal-size edits in one second.
    linecache.cache.pop(str(path), None)
    code = compile(source, str(path), "exec", dont_inherit=True)
    spec = module.__spec__

    def load(target):
        # superreload clears the namespace. Restore metadata for relative imports.
        vars(target).update(vars(module_from_spec(spec)))
        exec(code, vars(target))
        return target

    superreload(module, reload=load, old_objects=old_objects)


def install(shell):
    """Refresh imported .py modules from this assignment before each cell."""
    root = (Path.cwd() / "cs231n").resolve()
    if getattr(shell, "_cs231n_source_root", None) == root:
        return

    # Retain references from earlier 'from ... import ...' calls in a live kernel.
    reloader = shell.find_line_magic("autoreload").__self__._reloader
    kernel = getattr(shell, "kernel", None)
    sources = {}

    def sync_sources(lines):
        # Keep VS Code's background requests usable while a file is incomplete.
        if kernel is not None and kernel.get_parent().get("content", {}).get("silent"):
            return lines

        for name, module in sys.modules.copy().items():
            if not name.startswith("cs231n."):
                continue
            filename = getattr(module, "__file__", None)
            if not filename or not filename.endswith(".py"):
                continue
            path = Path(filename)
            if not path.is_relative_to(root) or path.name == "__init__.py":
                continue

            # Use one reloader per module. Retry failed saves on the next cell.
            if module not in sources:
                reloader.mark_module_skipped(name)
            source = path.read_bytes()
            if source != sources.get(module):
                sources.pop(module, None)
                _reload_source(module, path, source, reloader.old_objects)
                sources[module] = source
        return lines

    # A transform can stop a cell on a broken save. Event callbacks cannot.
    sync_sources.has_side_effects = True
    shell.input_transformers_post.append(sync_sources)
    shell._cs231n_source_root = root
