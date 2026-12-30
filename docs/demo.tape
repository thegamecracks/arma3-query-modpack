# docs/demo.tape
Output docs/demo.gif
# Optimize after rendering: gifsicle -O3 --lossy=30 docs/demo.gif -o docs/demo.gif

Require bash
Require uv

Set Shell "bash"
Set FontFamily "Cascadia Code"
Set FontSize 24
Set Columns 73
Set Rows 40
Set Theme "Catppuccin Mocha"
Set Padding 20
Set TypingSpeed 50ms
Set WindowBar Colorful
Set BorderRadius 8
Set MarginFill "#1e1e2e"
Set Margin 20
Set WaitTimeout 30s

Hide
Type@0ms "export PS1='$ '" Enter
Type@0ms "uv tool uninstall arma3-query-modpack >/dev/null 2>&1 || true" Enter
Type@0ms "clear && echo demo-''ready" Enter
Wait+Screen /demo-ready/
Type@0ms "clear" Enter
Show

Type "uv tool install arma3-query-modpack"
Sleep 1s
Enter
Wait+Screen /Installed 1 executable/
Sleep 1s

Type "arma3-query-modpack arma.thegamecracks.xyz"
Sleep 1s
Enter
Wait+Screen /total/
Sleep 1s

Type "arma3-query-modpack -f html arma.thegamecracks.xyz"
Sleep 1s
Enter
Sleep 3s
