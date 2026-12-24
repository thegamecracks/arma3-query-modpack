"""Format Arma 3 Launcher HTML presets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from .steam import workshop_url

if TYPE_CHECKING:
    from little_a2s import Arma3Rules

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


@dataclass(frozen=True, slots=True)
class HtmlPreset:
    """Rendered Arma 3 Launcher HTML preset and omitted Creator DLC IDs."""

    content: str
    omitted_dlcs: tuple[int, ...]


def format_html_preset(rules: Arma3Rules) -> HtmlPreset:
    """Render an Arma 3 Launcher HTML preset for the given server rules."""
    rows: list[str] = []
    omitted_dlcs: list[int] = []
    for mod in rules.mods:
        if mod.dlc:
            omitted_dlcs.append(mod.steam_id)
            continue
        if mod.steam_id == 0:
            rows.append(
                _LOCAL_ROW_TEMPLATE.format(
                    name=escape(mod.name),
                    meta_name=escape(mod.name, {'"': "&quot;"}),
                ),
            )
        else:
            rows.append(
                _ROW_TEMPLATE.format(
                    name=escape(mod.name),
                    url=workshop_url(mod.steam_id),
                ),
            )
    content = _HEADER + "".join(rows) + _FOOTER
    return HtmlPreset(content=content, omitted_dlcs=tuple(omitted_dlcs))
