Output assets/readme/smoke-demo.gif

Set Shell "powershell"
Set FontSize 16
Set Width 1100
Set Height 460
Set Padding 22
Set Margin 12
Set MarginFill "#070D10"
Set BorderRadius 12
Set WindowBar Colorful
Set Framerate 15
Set TypingSpeed 40ms
Set PlaybackSpeed 1.0

Hide
Type "function prompt { 'PS mapmaxxing> ' }; cls"
Enter
Sleep 2s
Show

Sleep 400ms
Type "cd backend; .\.venv\Scripts\python.exe -m pytest tests -q"
Sleep 250ms
Enter
Wait+Screen@25s /69 passed/

Type "cd ..\frontend; npm run lint; npm run build; cd .."
Sleep 250ms
Enter
Wait+Screen@25s /built in/
Sleep 2.5s
