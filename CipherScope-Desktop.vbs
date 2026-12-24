Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = root
guiExe = root & "\.venv\Scripts\cipherscope-desktop.exe"
If fso.FileExists(guiExe) Then
    shell.Run """" & guiExe & """", 0, False
Else
    envPython = root & "\.venv\Scripts\pythonw.exe"
    If Not fso.FileExists(envPython) Then
        envPython = "pythonw.exe"
    End If
    Set procEnv = shell.Environment("PROCESS")
    procEnv("PYTHONPATH") = root & "\backend"
    shell.Run """" & envPython & """ -m cipherscope desktop", 0, False
End If
