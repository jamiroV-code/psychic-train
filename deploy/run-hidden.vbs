' Silent GUI-subsystem launcher for Task Scheduler PowerShell scripts.
' Invoked via wscript.exe //B //Nologo so Windows 11 Default Terminal
' (WindowsTerminal.exe) never flashes a window or attaches a host console.
Option Explicit

If WScript.Arguments.Count < 1 Then
    WScript.Quit 2
End If

Dim shell, psExe, scriptPath, cmd, i, arg
Set shell = CreateObject("WScript.Shell")
psExe = shell.ExpandEnvironmentStrings("%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe")
scriptPath = WScript.Arguments(0)

cmd = """" & psExe & """ -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & scriptPath & """"

For i = 1 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    If Left(arg, 1) = "-" And InStr(arg, " ") = 0 And InStr(arg, """") = 0 Then
        cmd = cmd & " " & arg
    Else
        arg = Replace(arg, """", "\""")
        If Right(arg, 1) = "\" And Len(arg) > 3 Then
            arg = Left(arg, Len(arg) - 1)
        End If
        cmd = cmd & " """ & arg & """"
    End If
Next

Dim exitCode
exitCode = shell.Run(cmd, 0, True)
WScript.Quit exitCode
