"""
Tests du portage Windows : sélection des fichiers de config, commandes
destructives Windows, détection GUI, construction des arguments du shell et
décodage de la sortie console.

Les parties réellement spécifiques à Windows sont ignorées sur les autres OS.
"""
import sys

import pytest

import services.app_paths as app_paths
import services.planner as planner
from services.shell_exec import is_dangerous as exec_is_dangerous
from services.shell_stream import (
    _is_dangerous as stream_is_dangerous,
    is_gui_command,
    is_windows_dangerous,
)

IS_WINDOWS = sys.platform == "win32"


# ── Prompt du planificateur (plateforme) ──────────────────────────────────────

class TestPlannerPrompt:
    def test_windows_prompt(self, monkeypatch):
        monkeypatch.setattr(planner.sys, "platform", "win32")
        prompt = planner._plan_system_prompt()
        assert "Windows" in prompt
        assert "PowerShell" in prompt
        assert "$env:USERPROFILE" in prompt
        assert "EndeavourOS" not in prompt

    def test_linux_prompt(self, monkeypatch):
        monkeypatch.setattr(planner.sys, "platform", "linux")
        prompt = planner._plan_system_prompt()
        assert "Linux" in prompt
        assert "~/Documents/GitHub" in prompt
        assert "$env:USERPROFILE" not in prompt


# ── Sélection des fichiers de configuration ───────────────────────────────────

class TestAppPaths:
    def test_windows_files_selected(self, monkeypatch, tmp_path):
        (tmp_path / "system_prompt.txt").write_text("linux", encoding="utf-8")
        (tmp_path / "system_prompt_windows.txt").write_text("windows", encoding="utf-8")
        (tmp_path / "skills").mkdir()
        (tmp_path / "skills_windows").mkdir()

        monkeypatch.setattr(app_paths, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(app_paths, "IS_WINDOWS", True)

        assert app_paths.system_prompt_file().name == "system_prompt_windows.txt"
        assert app_paths.skills_dir().name == "skills_windows"

    def test_linux_files_selected(self, monkeypatch, tmp_path):
        (tmp_path / "system_prompt.txt").write_text("linux", encoding="utf-8")
        (tmp_path / "system_prompt_windows.txt").write_text("windows", encoding="utf-8")
        (tmp_path / "skills").mkdir()
        (tmp_path / "skills_windows").mkdir()

        monkeypatch.setattr(app_paths, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(app_paths, "IS_WINDOWS", False)

        assert app_paths.system_prompt_file().name == "system_prompt.txt"
        assert app_paths.skills_dir().name == "skills"

    def test_windows_falls_back_when_missing(self, monkeypatch, tmp_path):
        (tmp_path / "system_prompt.txt").write_text("linux", encoding="utf-8")
        (tmp_path / "skills").mkdir()

        monkeypatch.setattr(app_paths, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(app_paths, "IS_WINDOWS", True)

        assert app_paths.system_prompt_file().name == "system_prompt.txt"
        assert app_paths.skills_dir().name == "skills"


# ── Commandes destructives Windows ────────────────────────────────────────────

class TestWindowsDangerousPatterns:
    @pytest.mark.parametrize("cmd", [
        "format C:",
        "diskpart",
        "Remove-Item -Recurse -Force C:\\",
        "rd /s /q C:\\",
        r"del /f /s /q C:\*",
        "bcdedit /delete",
        "vssadmin delete shadows /all",
        r"reg delete HKLM\Software\Foo",
        "Stop-Computer",
        "Restart-Computer -Force",
    ])
    def test_blocked(self, cmd):
        assert is_windows_dangerous(cmd) is True
        assert stream_is_dangerous(cmd) is True
        assert exec_is_dangerous(cmd) is True

    @pytest.mark.parametrize("cmd", [
        r"Remove-Item -Recurse -Force .\build",
        r"Get-ChildItem C:\Users",
        "winget upgrade --all",
        "Write-Output hello",
    ])
    def test_allowed(self, cmd):
        assert is_windows_dangerous(cmd) is False


# ── Détection GUI Windows ─────────────────────────────────────────────────────

@pytest.mark.skipif(not IS_WINDOWS, reason="détection GUI Windows")
class TestWindowsGuiCommand:
    @pytest.mark.parametrize("cmd", [
        "notepad",
        'start "" notepad',
        "Start-Process msedge",
        "explorer C:\\Users",
    ])
    def test_gui(self, cmd):
        assert is_gui_command(cmd) is True

    @pytest.mark.parametrize("cmd", [
        "Get-ChildItem",
        "Get-Location",
        "Write-Output hello",
    ])
    def test_not_gui(self, cmd):
        assert is_gui_command(cmd) is False


# ── Implémentation ConPTY (Windows uniquement) ────────────────────────────────

@pytest.mark.skipif(not IS_WINDOWS, reason="implémentation Windows")
class TestShellStreamWin:
    def test_build_argv_powershell(self, monkeypatch):
        from config import settings
        from services import shell_stream_win

        monkeypatch.setattr(settings, "SHELL_EXECUTABLE",
                            r"C:\Program Files\PowerShell\7\pwsh.exe")
        argv = shell_stream_win.build_argv("Get-Location")
        assert argv[0].lower().endswith("pwsh.exe")
        assert "-NoLogo" in argv
        assert argv[-2:] == ["-Command", "Get-Location"]

    def test_build_argv_cmd(self, monkeypatch):
        from config import settings
        from services import shell_stream_win

        monkeypatch.setattr(settings, "SHELL_EXECUTABLE", "cmd.exe")
        argv = shell_stream_win.build_argv("dir")
        assert argv[0].lower().endswith("cmd.exe")
        assert "/c" in argv
        assert argv[-1] == "dir"

    def test_decode_output(self):
        from services import shell_stream_win

        assert shell_stream_win.decode_output(b"hello") == "hello"
        assert shell_stream_win.decode_output("café") == "café"
        assert shell_stream_win.decode_output("café".encode("utf-8")) == "café"
