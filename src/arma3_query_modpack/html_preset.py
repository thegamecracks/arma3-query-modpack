"""Format Arma 3 Launcher HTML presets."""

from __future__ import annotations

from collections.abc import Generator, Iterable
from dataclasses import dataclass
from xml.sax.saxutils import escape

from .modpack import CreatorDlc, Modpack, ModpackEntry
from .report import OmittedCreatorDlc, OmittedEntry
from .steam import workshop_url

_IMPORT_NOTE = (
    "To import this preset, drag this file onto the Launcher window. "
    "Or click the MODS tab, then PRESET in the top right, then IMPORT at the bottom, "
    "and finally select this file."
)

_HEADER = (
    """<?xml version="1.0" encoding="utf-8"?>
<html>
  <!--Created by arma3-query-modpack: https://github.com/thegamecracks/arma3-query-modpack-->
  <head>
    <meta name="arma:Type" content="list" />
    <meta name="generator" content="Arma 3 Launcher - https://arma3.com" />
    <title>Arma 3</title>
    <link href="https://fonts.googleapis.com/css?family=Roboto" rel="stylesheet" type="text/css" />
    <style>
body {
\tmargin: 0;
\tpadding: 0;
\tcolor: #fff;
\tbackground: #000;
}

body, th, td {
\tfont: 95%/1.3 Roboto, Segoe UI, Tahoma, Arial, Helvetica, sans-serif;
}

td {
    padding: 3px 30px 3px 0;
}

h1 {
    padding: 20px 20px 0 20px;
    color: white;
    font-weight: 200;
    font-family: segoe ui;
    font-size: 3em;
    margin: 0;
}

em {
    font-variant: italic;
    color:silver;
}

.before-list {
    padding: 5px 20px 10px 20px;
}

.mod-list {
    background: #222222;
    padding: 20px;
}

.dlc-list {
    background: #222222;
    padding: 20px;
}

.footer {
    padding: 20px;
    color:gray;
}

.whups {
    color:gray;
}

a {
    color: #D18F21;
    text-decoration: underline;
}

a:hover {
    color:#F1AF41;
    text-decoration: none;
}

.from-steam {
    color: #449EBD;
}
.from-local {
    color: gray;
}

</style>
  </head>
  <body>
    <h1>Arma 3 Mods</h1>
    <p class="before-list">
      <em>@@IMPORT_NOTE@@</em>
    </p>
    <div class="mod-list">
      <table>
"""
).replace("@@IMPORT_NOTE@@", _IMPORT_NOTE)

_ROW_TEMPLATE = """        <tr data-type="ModContainer">
          <td data-type="DisplayName">{name}</td>
          <td>
            <span class="from-steam">Steam</span>
          </td>
          <td>
            <a href="{url}" data-type="Link">{url}</a>
          </td>
        </tr>
"""

_LOCAL_ROW_TEMPLATE = """        <tr data-type="ModContainer">
          <td data-type="DisplayName">{name}</td>
          <td>
            <span class="from-local">Local</span>
          </td>
          <td>
            <span class="whups" data-type="Link" data-meta="local:{meta_name}|{meta_name}|" />
          </td>
        </tr>
"""

_FOOTER = """      </table>
    </div>
    <div class="footer">
      <span>Created by arma3-query-modpack by thegamecracks.</span>
    </div>
  </body>
</html>"""


@dataclass(frozen=True, slots=True, kw_only=True)
class HtmlPreset:
    """Rendered Arma 3 Launcher HTML preset and omitted entries in server order."""

    content: str
    omitted: tuple[OmittedEntry, ...]


def _iter_rows(entries: Iterable[ModpackEntry]) -> Generator[str]:
    for entry in entries:
        if isinstance(entry, CreatorDlc):
            continue

        if not entry.has_workshop_id:
            yield _LOCAL_ROW_TEMPLATE.format(
                name=escape(entry.name),
                meta_name=escape(entry.name, {'"': "&quot;"}),
            )
        else:
            yield _ROW_TEMPLATE.format(
                name=escape(entry.name),
                url=workshop_url(entry.steam_id),
            )


def _iter_omitted_entries(
    entries: Iterable[ModpackEntry],
) -> Generator[OmittedEntry]:
    for entry in entries:
        if isinstance(entry, CreatorDlc):
            yield OmittedCreatorDlc(steam_id=entry.steam_id, name=entry.name)


def format_html_preset(modpack: Modpack) -> HtmlPreset:
    """Render an Arma 3 Launcher HTML preset for the given Modpack."""
    content = _HEADER + "".join(_iter_rows(modpack.entries)) + _FOOTER

    return HtmlPreset(
        content=content,
        omitted=tuple(_iter_omitted_entries(modpack.entries)),
    )
