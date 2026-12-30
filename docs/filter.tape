# docs/filter.tape
# Rendering requires the author's local Arma 3 Mod libraries under the default
# Linux Steam paths (~/.steam/steam/steamapps/common/Arma 3 and
# ~/.steam/steam/steamapps/workshop/content/107410).
Output docs/filter.gif
# Optimize after rendering: gifsicle -O3 --lossy=30 docs/filter.gif -o docs/filter.gif

Require bash
Require uv

Set Shell "bash"
Set FontFamily "Cascadia Code"
Set FontSize 24
Set Columns 82
Set Rows 18
Set Theme "Catppuccin Mocha"
Set Padding 20
Set TypingSpeed 50ms
Set WindowBar Colorful
Set BorderRadius 8
Set MarginFill "#1e1e2e"
Set Margin 20

Hide
Type@0ms "export PS1='$ '" Enter
Type@0ms "uv tool uninstall arma3-query-modpack >/dev/null 2>&1 || true" Enter
Type@0ms "uv tool install . && echo install-''ok" Enter
Wait+Screen /install-ok/
Type@0ms "clear" Enter
Show

Type "arma3-query-modpack filter arma.thegamecracks.xyz"
Sleep 1s
Enter
Wait+Screen /total/
Sleep 2s

ScrollUp@25ms 80
Sleep 3s
