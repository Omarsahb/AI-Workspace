"""Command line entrypoint for WB AI."""
from __future__ import annotations

import asyncio
import webbrowser

import click
import uvicorn

from .config import ensure_dirs
from .db import ensure_db
from .skills import seed_builtin_skills
from .plugins import seed_builtin_plugins


@click.group()
def main() -> None:
    """WB AI — local AI server."""


@main.command()
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", default=11435, show_default=True)
@click.option("--open", "open_browser", is_flag=True)
@click.option("--reload", is_flag=True)
def serve(host, port, open_browser, reload):
    ensure_dirs()
    ensure_db()
    asyncio.run(seed_builtin_skills())
    asyncio.run(seed_builtin_plugins())
    if open_browser:
        webbrowser.open(f"http://{host}:{port}/")
    uvicorn.run("wb_ai.api.server:app", host=host, port=port, reload=reload)


@main.command()
def init():
    ensure_dirs()
    ensure_db()
    asyncio.run(seed_builtin_skills())
    asyncio.run(seed_builtin_plugins())
    click.echo("WB AI initialized. Data dir ready.")


@main.command()
@click.argument("path")
def add(path):
    import asyncio as _a
    from .library import add_file
    ensure_dirs()
    ensure_db()
    item = _a.run(add_file(path))
    click.echo(f"Added: {item['title']} -> {item['path']}")


@main.command()
def models():
    import asyncio as _a
    from .providers.manager import ProviderManager
    m = ProviderManager()
    click.echo(_a.run(m.list_all_models()))


if __name__ == "__main__":
    main()
