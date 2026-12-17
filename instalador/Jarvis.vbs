Option Explicit
Dim shell, pasta
Set shell = CreateObject("WScript.Shell")
pasta = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
' Abre o Jarvis com a janela do terminal minimizada (7)
shell.CurrentDirectory = pasta
shell.Run """" & pasta & "\Jarvis HUD.bat""", 7, False
