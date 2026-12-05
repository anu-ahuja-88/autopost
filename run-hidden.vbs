' Starts run.cmd with no visible window and waits for it to finish.
Dim here
here = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run """" & here & "\run.cmd""", 0, True
