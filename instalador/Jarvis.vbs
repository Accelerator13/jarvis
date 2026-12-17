Option Explicit
' Abre o J.A.R.V.I.S.
'   (sem argumentos)  janela do terminal minimizada
'   --bandeja         escondido, so o icone perto do relogio
'   --direto          nao passa pelas tarefas de administrador (usado por elas mesmas)
' Se a "permissao total" estiver ligada (permissao_total.ps1), abre pela tarefa do
' Agendador, que roda como administrador sem a tela do UAC.
Dim shell, pasta, i, bandeja, direto, tarefa
Set shell = CreateObject("WScript.Shell")
pasta = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
bandeja = False : direto = False
For i = 0 To WScript.Arguments.Count - 1
    If LCase(WScript.Arguments(i)) = "--bandeja" Then bandeja = True
    If LCase(WScript.Arguments(i)) = "--direto" Then direto = True
Next

If Not direto Then
    If bandeja Then tarefa = "Jarvis (bandeja)" Else tarefa = "Jarvis"
    If shell.Run("schtasks /Query /TN """ & tarefa & """", 0, True) = 0 Then
        If shell.Run("schtasks /Run /TN """ & tarefa & """", 0, True) = 0 Then WScript.Quit 0
    End If
End If

shell.CurrentDirectory = pasta
If bandeja Then
    shell.Run """" & pasta & "\Jarvis HUD.bat"" --bandeja", 0, False
Else
    shell.Run """" & pasta & "\Jarvis HUD.bat""", 7, False
End If
