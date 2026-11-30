import asyncio
import os
import re
import shlex
import subprocess
import sys

from config import settings
# Détection root / nettoyage partagés avec le chemin streaming (PTY)
from services.shell_stream import (
    needs_root as needs_sudo,
    sanitize,
    _is_aur_helper,
    _strip_leading_sudo,
    WINDOWS_DANGEROUS_PATTERNS,
)

_IS_WINDOWS = sys.platform == "win32"

DANGEROUS_PATTERNS = [
    r"rm\s+-rf\s+/",
    r"dd\s+if=",
    r"mkfs\.",
    r":\(\)\s*\{.*\}",  # fork bomb
    r">\s+/dev/sd",
]


def is_dangerous(cmd: str) -> bool:
    return (
        any(re.search(p, cmd) for p in DANGEROUS_PATTERNS)
        or any(re.search(p, cmd, re.IGNORECASE) for p in WINDOWS_DANGEROUS_PATTERNS)
    )


async def _kill_tree(proc) -> None:
    """Tue le processus et ses enfants (Windows : taskkill /T)."""
    if _IS_WINDOWS:
        try:
            killer = await asyncio.create_subprocess_exec(
                "taskkill", "/PID", str(proc.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await killer.wait()
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


async def execute_command(cmd: str, sudo_password: str | None = None) -> dict:
    if is_dangerous(cmd):
        return {"status": "blocked", "output": "Commande bloquée : pattern dangereux détecté."}

    if not _IS_WINDOWS and needs_sudo(cmd) and not sudo_password:
        return {"status": "needs_sudo", "output": "Cette commande requiert le mot de passe root."}

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    actual_cmd = sanitize(cmd)

    try:
        if _IS_WINDOWS:
            from services.shell_stream_win import build_argv, decode_output

            proc = await asyncio.create_subprocess_exec(
                *build_argv(actual_cmd),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=env,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        else:
            if sudo_password and needs_sudo(cmd):
                pw = shlex.quote(sudo_password)
                if _is_aur_helper(cmd):
                    # Les aides AUR refusent sudo : amorcer le timestamp sudo puis lancer telle quelle.
                    actual_cmd = f"echo {pw} | sudo -S -v && {sanitize(cmd)}"
                else:
                    clean = _strip_leading_sudo(sanitize(cmd))
                    actual_cmd = f"echo {pw} | sudo -S {clean}"

            proc = await asyncio.create_subprocess_shell(
                actual_cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=env,
            )

        comm = asyncio.ensure_future(proc.communicate())
        try:
            stdout, _ = await asyncio.wait_for(comm, timeout=settings.SHELL_TIMEOUT)
        except asyncio.TimeoutError:
            comm.cancel()
            await _kill_tree(proc)
            try:
                await comm
            except (asyncio.CancelledError, Exception):
                pass
            return {"status": "timeout", "output": f"Timeout après {settings.SHELL_TIMEOUT}s"}

        output = decode_output(stdout) if _IS_WINDOWS else stdout.decode("utf-8", errors="replace")
        return {"status": "ok", "returncode": proc.returncode, "output": output}
    except asyncio.TimeoutError:
        if "proc" in locals():
            await _kill_tree(proc)
        return {"status": "timeout", "output": f"Timeout après {settings.SHELL_TIMEOUT}s"}
    except Exception as e:
        return {"status": "error", "output": str(e)}
