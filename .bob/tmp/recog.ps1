Add-Type -AssemblyName System.Speech
$ci = New-Object System.Globalization.CultureInfo("en-US")
$e = New-Object System.Speech.Recognition.SpeechRecognitionEngine($ci)
$e.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$e.SetInputToWaveFile("C:\IBM\ai_project\data-reconciliation-platform\.bob\tmp\first477.wav")
$out = New-Object System.Collections.ArrayList
while ($true) { $r = $e.Recognize(); if ($r -eq $null) { break }; [void]$out.Add(("{0:N0}s: {1}" -f $r.Audio.AudioPosition.TotalSeconds, $r.Text)) }
$out | Set-Content "C:\IBM\ai_project\data-reconciliation-platform\.bob\tmp\first477_transcript.txt"
