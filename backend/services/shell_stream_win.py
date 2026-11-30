"""Exécution shell sous Windows via ConPTY (pywinpty), avec repli sur pipes.

Le module expose la même interface que ``shell_stream.stream_pty`` :
un générateur asynchrone d'événements ``chunk`` / ``waiting`` / ``done`` /
``error``. ``shell_stream`` délègue ici quand ``sys.platform == "win32"``.

Choix du shell (configurable via ``SHELL_EXECUTABLE`` dans .env) :
  1. ``SHELL_EXECUTABLE`` s'il est renseigné ;
  2. ``pwsh.exe`` (PowerShell 7) s'il est installé ;
  3. ``powershell.exe`` (Windows PowerShell 5.1) sinon.
``cmd.exe`` est utilisable en mettant ``SHELL_EXECUTABLE=cmd.exe``.
"""

from __future__ import annotations

import asyncio
import ctypes
import locale
import os
import re
import shutil
import subprocess
import threading

try:
    import winpty
except ImportError:  # pragma: no cover - dépend de la plateforme
    winpty = None

_EOF = object()

# Même expression que shell_stream.ANSI_RE (dupliquée pour éviter l'import
# circulaire au chargement du module).
_ANSI_RE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

# Mémoire / tampon de lecture
_READ_SIZE = 8192


def _shell_stream():
    """Import tardif de shell_stream (évite le cycle d'import)."""
    from services import shell_stream
    return shell_stream


def _console_encodings() -> list[str]:
    """Encodages à essayer pour décoder la sortie console Windows."""
    encodings = ["utf-8"]
    try:
        encodings.append(f"cp{ctypes.windll.kernel32.GetOEMCP()}")
    except Exception:
        pass
    try:
        encodings.append(locale.getpreferredencoding(False))
    except Exception:
        pass
    encodings.append("cp437")
    unique: list[str] = []
    for enc in encodings:
        if enc and enc.lower() not in unique:
            unique.append(enc.lower())
    return unique


_ENCODINGS = _console_encodings()


def decode_output(data: bytes | str) -> str:
    """Décode la sortie d'un processus Windows (OEM / UTF-8 / cp1252)."""
    # pywinpty >= 3 renvoie déjà des str ; les anciennes versions des bytes.
    if isinstance(data, str):
        return data
    for enc in _ENCODINGS:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


# Compatibilité interne (ancien nom privé).
_decode = decode_output


def build_argv(cmd: str) -> list[str]:
    """Construit la ligne d'arguments du shell configuré pour ``cmd``."""
    return _build_argv(cmd)


def _shell_executable() -> str:
    from config import settings

    configured = (getattr(settings, "SHELL_EXECUTABLE", "") or "").strip()
    if configured:
        return configured
    return shutil.which("pwsh") or shutil.which("powershell") or "powershell.exe"


def _build_argv(cmd: str) -> list[str]:
    shell = _shell_executable()
    name = os.path.basename(shell).lower()
    if name in ("cmd", "cmd.exe"):
        return [shell, "/d", "/s", "/c", cmd]
    if "powershell" in name or name.startswith("pwsh"):
        return [
            shell,
            "-NoLogo",
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-Command", cmd,
        ]
    # Shell personnalisé : on lui passe la commande en un seul argument.
    return [shell, cmd]


def _environment(cols: int, rows: int) -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "TERM": "xterm-256color",
        "COLUMNS": str(cols),
        "LINES": str(rows),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "POWERSHELL_TELEMETRY_OPTOUT": "1",
        "PYTHONLEGACYWINDOWSSTDIO": "0",
    })
    return env


def _terminate(proc) -> None:
    try:
        if proc.isalive():
            proc.terminate(force=True)
    except Exception:
        pass


async def stream_pty(
    cmd: str,
    sudo_password: str | None = None,
    timeout: int = 600,
    cols: int = 120,
    rows: int = 40,
    stdin_queue: asyncio.Queue | None = None,
):
    """Exécute ``cmd`` dans un ConPTY et yield les événements de streaming."""
    ss = _shell_stream()

    if ss._is_dangerous(cmd):
        yield {"type": "error", "message": "⛔ Commande bloquée : pattern dangereux."}
        return

    actual_cmd = ss.sanitize(cmd)
    argv = _build_argv(actual_cmd)
    env = _environment(cols, rows)

    if winpty is None:
        async for event in _stream_pipes(argv, timeout, stdin_queue):
            yield event
        return

    try:
        proc = winpty.PtyProcess.spawn(argv, dimensions=(rows, cols), env=env)
    except Exception:
        # ConPTY indisponible (Windows trop ancien, etc.) → repli pipes.
        async for event in _stream_pipes(argv, timeout, stdin_queue):
            yield event
        return

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    eof = threading.Event()

    def _reader() -> None:
        try:
            while True:
                data = proc.read(_READ_SIZE)
                if not data:
                    break
                loop.call_soon_threadsafe(queue.put_nowait, data)
        except (EOFError, OSError, ValueError):
            pass
        finally:
            eof.set()
            try:
                loop.call_soon_threadsafe(queue.put_nowait, _EOF)
            except RuntimeError:
                # Boucle déjà fermée (annulation de la requête).
                pass

    threading.Thread(
        target=_reader, name="mi-saina-conpty", daemon=True
    ).start()

    started = loop.time()
    last_output = started
    idle_warned = False
    finished = False
    returncode: int | None = None

    try:
        while True:
            now = loop.time()

            if now - started > timeout:
                _terminate(proc)
                yield {"type": "chunk", "text": f"\n[⏱ Timeout après {timeout}s]\n"}
                break

            got_data = False
            while True:
                try:
                    item = queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
                if item is _EOF:
                    finished = True
                    continue
                text = _ANSI_RE.sub("", _decode(item))
                if text:
                    yield {"type": "chunk", "text": text}
                    last_output = now
                    idle_warned = False
                    got_data = True

            if stdin_queue is not None:
                while True:
                    try:
                        user_input = stdin_queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    try:
                        proc.write(f"{user_input}\r\n")
                    except Exception:
                        break
                    yield {"type": "chunk", "text": f"{user_input}\n"}
                    last_output = loop.time()
                    idle_warned = False
                    got_data = True

            try:
                alive = proc.isalive()
            except Exception:
                alive = False

            if finished and queue.empty():
                break

            if (not got_data and not finished and alive
                    and not idle_warned and now - last_output > 1.5):
                idle_warned = True
                yield {"type": "waiting"}

            if not alive and not got_data and queue.empty():
                break

            await asyncio.sleep(0.02)
    finally:
        try:
            returncode = proc.exitstatus
        except Exception:
            returncode = None
        _terminate(proc)
        try:
            proc.close()
        except Exception:
            pass

    yield {"type": "done", "returncode": returncode if isinstance(returncode, int) else -1}


async def _stream_pipes(
    argv: list[str],
    timeout: int,
    stdin_queue: asyncio.Queue | None,
):
    """Repli sans PTY : sous-processus asyncio avec pipes (sortie bufferisée)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
    except Exception as exc:
        yield {"type": "error", "message": f"Lancement impossible : {exc}"}
        return

    loop = asyncio.get_running_loop()
    started = loop.time()
    last_output = started
    idle_warned = False

    try:
        while True:
            now = loop.time()
            if now - started > timeout:
                proc.kill()
                yield {"type": "chunk", "text": f"\n[⏱ Timeout après {timeout}s]\n"}
                break

            got_data = False
            try:
                data = await asyncio.wait_for(proc.stdout.read(_READ_SIZE), timeout=0.1)
            except asyncio.TimeoutError:
                data = b""
            if data:
                text = _ANSI_RE.sub("", _decode(data))
                if text:
                    yield {"type": "chunk", "text": text}
                    last_output = now
                    idle_warned = False
                    got_data = True

            if stdin_queue is not None:
                while True:
                    try:
                        user_input = stdin_queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    proc.stdin.write(f"{user_input}\r\n".encode("utf-8"))
                    await proc.stdin.drain()
                    yield {"type": "chunk", "text": f"{user_input}\n"}
                    last_output = loop.time()
                    idle_warned = False
                    got_data = True

            if (not got_data and proc.returncode is None
                    and not idle_warned and now - last_output > 1.5):
                idle_warned = True
                yield {"type": "waiting"}

            if proc.returncode is not None:
                # Dernière lecture pour vider le tampon.
                try:
                    rest = await asyncio.wait_for(proc.stdout.read(_READ_SIZE), timeout=0.3)
                except asyncio.TimeoutError:
                    rest = b""
                if rest:
                    yield {"type": "chunk", "text": _ANSI_RE.sub("", _decode(rest))}
                break

            await asyncio.sleep(0.01)
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            await proc.wait()
        except Exception:
            pass

    yield {"type": "done", "returncode": proc.returncode if proc.returncode is not None else -1}


async def launch_gui(cmd: str):
    """Ouvre un fichier/URL ou lance une application graphique, sans bloquer."""
    ss = _shell_stream()
    inner = ss.sanitize(cmd).rstrip("&").strip()

    # Le modèle peut produire « start "" chemin », « Start-Process -FilePath chemin »,
    # « explorer chemin » ou directement un chemin/URL.
    target = re.sub(
        r'^(?:start\s+("")?\s*|start-process\s+(?:-filepath\s+)?|explorer(?:\.exe)?\s+)',
        '', inner, flags=re.IGNORECASE,
    ).strip()
    candidate = os.path.expandvars(os.path.expanduser(target.strip('"')))

    try:
        if os.path.exists(candidate) or re.match(r'^[a-z]+://', target, re.IGNORECASE):
            os.startfile(candidate)  # noqa: S606 - ouverture voulue par l'utilisateur
            yield {"type": "chunk", "text": f"🪟 Ouvert : {candidate}\n"}
            yield {"type": "done", "returncode": 0}
            return

        subprocess.Popen(
            _build_argv(inner),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.DETACHED_PROCESS
            ),
        )
        yield {"type": "chunk", "text": f"🪟 Application lancée : {inner}\n"}
        yield {"type": "done", "returncode": 0}
    except Exception as exc:
        yield {"type": "error", "message": f"Lancement impossible : {exc}"}
