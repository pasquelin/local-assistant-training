"""The same few orders, in the shell of each system."""
import base64
import shlex
import subprocess

ENGINE = "LOCAL_ASSISTANT_FOLDER"


class Posix:
    separator = "/"

    @staticmethod
    def prepare() -> str:
        """Creates the folders, and writes the path of their parent."""
        return "mkdir -p local-assistant/profile local-assistant/engine && cd local-assistant && pwd"

    @staticmethod
    def run(root: str, command: list[str]) -> str:
        folder = shlex.quote(root)
        # The server gives each command its own group: its number is enough to end everything.
        return (
            f"echo $$ > {folder}/command && cd {folder}/profile && "
            f"export {ENGINE}={folder}/engine && exec {shlex.join(command)}"
        )

    @staticmethod
    def kill(root: str) -> str:
        return f"kill -9 -$(cat {shlex.quote(root)}/command)"

    @staticmethod
    def read(file: str) -> str:
        return f"[ ! -e {shlex.quote(file)} ] || cat {shlex.quote(file)}"


class Windows:
    separator = "\\"

    @staticmethod
    def prepare() -> str:
        return _powershell(
            "$p = New-Item -ItemType Directory -Force \"$HOME\\local-assistant\\profile\"\n"
            "$null = New-Item -ItemType Directory -Force \"$HOME\\local-assistant\\engine\"\n"
            "[Console]::Out.Write($p.Parent.FullName)"
        )

    @staticmethod
    def run(root: str, command: list[str]) -> str:
        # PowerShell 5 loses the quotes of the arguments. ProcessStartInfo keeps them.
        return _powershell(
            f"$PID | Set-Content -LiteralPath {_quote(root + '\\command')}\n"
            f"[Environment]::CurrentDirectory = {_quote(root + '\\profile')}\n"
            f"$env:{ENGINE} = {_quote(root + '\\engine')}\n"
            "$start = New-Object Diagnostics.ProcessStartInfo\n"
            f"$start.FileName = {_quote(command[0])}\n"
            f"$start.Arguments = {_quote(subprocess.list2cmdline(command[1:]))}\n"
            "$start.UseShellExecute = $false\n"
            "$process = [Diagnostics.Process]::Start($start)\n"
            "$process.WaitForExit()\n"
            "exit $process.ExitCode"
        )

    @staticmethod
    def kill(root: str) -> str:
        return _powershell(f"taskkill /T /F /PID (Get-Content -LiteralPath {_quote(root + '\\command')})\nexit $LASTEXITCODE")

    @staticmethod
    def read(file: str) -> str:
        return _powershell(
            f"if (Test-Path -LiteralPath {_quote(file)}) {{\n"
            f"$file = [IO.File]::Open({_quote(file)}, 'Open', 'Read', 'ReadWrite')\n"
            "$file.CopyTo([Console]::OpenStandardOutput()) }"
        )


def _powershell(script: str) -> str:
    script = "$ErrorActionPreference = 'Stop'\n$ProgressPreference = 'SilentlyContinue'\n" + script
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return f"powershell -NoProfile -NonInteractive -InputFormat Text -OutputFormat Text -EncodedCommand {encoded}"


def _quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"
