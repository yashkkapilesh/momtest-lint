# Record the README demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 760
Set Theme "Dracula"
Type "momtest-lint examples/bad_pitchy_interview.txt --max-fixes 3"
Sleep 500ms
Enter
Sleep 4s
Type "momtest-lint examples/great_momtest_interview.srt --max-fixes 1"
Sleep 500ms
Enter
Sleep 4s
Type "momtest-lint examples/mediocre_interview.vtt --out-dir reports/ -q && ls reports/"
Sleep 500ms
Enter
Sleep 3s
