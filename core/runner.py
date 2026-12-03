import locale
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

CREATE_NO_WINDOW = 0x08000000


def _decode_bytes(raw: bytes) -> str:
    """Smart decode for Windows scripts (supports both UTF-8 and GBK/CP936)."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        enc = locale.getpreferredencoding(False) or "gbk"
        return raw.decode(enc, errors="replace")


def _build_command(script_path: Path) -> List[str]:
    ext = script_path.suffix.lower()
    if ext in (".bat", ".cmd"):
        return ["cmd.exe", "/c", str(script_path)]
    elif ext == ".ps1":
        return [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
        ]
    elif ext == ".py":
        return [sys.executable, "-u", str(script_path)]
    else:
        return [str(script_path)]


def _kill_process_tree(pid: int) -> None:
    """Terminate a process and all its children on Windows."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=10,
        )
    except Exception:
        pass


class ScriptRunner:
    """Manages executing one-shot actions, toggles, and background services."""

    def __init__(
        self,
        on_log: Callable[[Dict[str, Any]], None],
        on_state_change: Callable[[Dict[str, Any]], None],
    ):
        self.on_log = on_log
        self.on_state_change = on_state_change
        self._lock = threading.Lock()
        self._processes: Dict[str, subprocess.Popen] = {}
        self._running_ids: set = set()
        self.logs: List[Dict[str, Any]] = []

    def emit_log(self, feature_id: str, feature_name: str, level: str, message: str) -> None:
        entry = {
            "time": time.strftime("%H:%M:%S"),
            "featureId": feature_id,
            "featureName": feature_name,
            "level": level,  # info | stdout | stderr | success | error | warn
            "message": message.rstrip("\r\n"),
        }
        if not entry["message"]:
            return
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 800:
                self.logs = self.logs[-600:]
        try:
            self.on_log(entry)
        except Exception:
            pass

    def clear_logs(self) -> None:
        with self._lock:
            self.logs.clear()

    def get_logs(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self.logs)

    def is_running(self, feature_id: str) -> bool:
        with self._lock:
            return feature_id in self._running_ids

    def get_running_ids(self) -> List[str]:
        with self._lock:
            return list(self._running_ids)

    def _make_env(self, feature: Dict[str, Any], param_values: Dict[str, Any]) -> Dict[str, str]:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["FH_FEATURE_ID"] = feature["id"]
        env["FH_FEATURE_DIR"] = feature["dir"]
        for k, v in (param_values or {}).items():
            val_str = str(v) if v is not None else ""
            env[k] = val_str
            env[f"FH_PARAM_{k}"] = val_str
        return env

    def probe_toggle_status(self, feature: Dict[str, Any]) -> Optional[bool]:
        """Run optional status script to detect actual system state."""
        status_script = feature.get("scripts", {}).get("status")
        if not status_script:
            return None
        script_path = Path(feature["dir"]) / status_script
        if not script_path.exists():
            return None
        try:
            cmd = _build_command(script_path)
            proc = subprocess.run(
                cmd,
                cwd=feature["dir"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=CREATE_NO_WINDOW,
                timeout=8,
            )
            out = _decode_bytes(proc.stdout).strip().lower()
            if out in ("on", "true", "1", "enabled"):
                return True
            if out in ("off", "false", "0", "disabled"):
                return False
            return proc.returncode == 0
        except Exception:
            return None

    def run_script_async(
        self,
        feature: Dict[str, Any],
        script_key: str,
        param_values: Dict[str, Any],
        on_complete: Optional[Callable[[bool, int], None]] = None,
    ) -> bool:
        fid = feature["id"]
        fname = feature["name"]
        script_rel = feature.get("scripts", {}).get(script_key)
        if not script_rel:
            self.emit_log(fid, fname, "error", f"未配置 '{script_key}' 脚本")
            if on_complete:
                on_complete(False, -1)
            return False

        script_path = Path(feature["dir"]) / script_rel
        if not script_path.exists():
            self.emit_log(fid, fname, "error", f"脚本文件不存在: {script_path}")
            if on_complete:
                on_complete(False, -1)
            return False

        with self._lock:
            if fid in self._running_ids:
                self.emit_log(fid, fname, "warn", "该功能正在运行中，请先停止或等待完成")
                return False
            self._running_ids.add(fid)

        self.on_state_change({"featureId": fid, "running": True})

        def _worker():
            exit_code = -1
            success = False
            try:
                env = self._make_env(feature, param_values)
                action_label = {"run": "运行", "on": "开启", "off": "关闭"}.get(script_key, script_key)
                self.emit_log(fid, fname, "info", f"▶ 开始{action_label} [{script_path.name}] ...")

                if feature.get("admin"):
                    self.emit_log(fid, fname, "warn", "正在请求管理员权限运行（请在弹出的 UAC 窗口中确认）...")
                    exit_code = self._run_elevated(script_path, feature["dir"], env)
                    success = exit_code == 0
                else:
                    cmd = _build_command(script_path)
                    proc = subprocess.Popen(
                        cmd,
                        cwd=feature["dir"],
                        env=env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        creationflags=CREATE_NO_WINDOW,
                    )
                    with self._lock:
                        self._processes[fid] = proc

                    assert proc.stdout is not None
                    for raw_line in iter(proc.stdout.readline, b""):
                        if not raw_line:
                            break
                        text = _decode_bytes(raw_line)
                        self.emit_log(fid, fname, "stdout", text)

                    proc.wait()
                    exit_code = proc.returncode
                    success = exit_code == 0

                if success:
                    self.emit_log(fid, fname, "success", f"✔ {action_label}完成 (退出码: {exit_code})")
                else:
                    self.emit_log(fid, fname, "error", f"✖ {action_label}结束 (退出码: {exit_code})")
            except Exception as e:
                self.emit_log(fid, fname, "error", f"执行异常: {e}")
                success = False
            finally:
                with self._lock:
                    self._processes.pop(fid, None)
                    self._running_ids.discard(fid)
                if on_complete:
                    try:
                        on_complete(success, exit_code)
                    except Exception:
                        pass
                self.on_state_change({"featureId": fid, "running": False})

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return True

    def _run_elevated(self, script_path: Path, cwd: str, env: Dict[str, str]) -> int:
        """Run a script with UAC elevation via PowerShell Start-Process."""
        ext = script_path.suffix.lower()
        escaped_path = str(script_path).replace("'", "''")
        escaped_cwd = str(cwd).replace("'", "''")
        if ext in (".bat", ".cmd"):
            ps_cmd = (
                f"$p = Start-Process -FilePath 'cmd.exe' "
                f"-ArgumentList '/c','\"\"\"{escaped_path}\"\"\"' "
                f"-WorkingDirectory '{escaped_cwd}' -Verb RunAs -PassThru -Wait; "
                f"exit $p.ExitCode"
            )
        elif ext == ".ps1":
            ps_cmd = (
                f"$p = Start-Process -FilePath 'powershell.exe' "
                f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','{escaped_path}' "
                f"-WorkingDirectory '{escaped_cwd}' -Verb RunAs -PassThru -Wait; "
                f"exit $p.ExitCode"
            )
        else:
            ps_cmd = (
                f"$p = Start-Process -FilePath '{escaped_path}' "
                f"-WorkingDirectory '{escaped_cwd}' -Verb RunAs -PassThru -Wait; "
                f"exit $p.ExitCode"
            )

        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", ps_cmd],
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )
        return proc.returncode

    def stop_feature(self, feature_id: str, feature_name: str = "") -> bool:
        with self._lock:
            proc = self._processes.get(feature_id)
        if not proc:
            return False
        self.emit_log(feature_id, feature_name or feature_id, "warn", "■ 正在停止进程...")
        _kill_process_tree(proc.pid)
        return True

    def stop_all(self) -> None:
        with self._lock:
            items = list(self._processes.items())
        for fid, proc in items:
            _kill_process_tree(proc.pid)
