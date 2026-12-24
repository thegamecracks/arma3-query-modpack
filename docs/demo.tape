# docs/demo.tape
Output docs/demo.gif
# Optimize after rendering: gifsicle -O3 --lossy=30 docs/demo.gif -o docs/demo.gif

Require bash
Require uv

Set Shell "bash"
Set FontFamily "Cascadia Code"
Set FontSize 18
Set Width 990
Set Height 1000
Set Theme "Catppuccin Mocha"
Set Padding 20
Set TypingSpeed 50ms
Set WindowBar Colorful
Set BorderRadius 8
Set MarginFill "#1e1e2e"
Set Margin 40
Set WaitTimeout 30s

Hide
Type "export PS1='$ '" Enter
Type "uv tool uninstall arma3-query-modpack >/dev/null 2>&1 || true" Enter
Type "clear && echo demo-''ready" Enter
Wait+Screen /demo-ready/
Type "clear" Enter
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
