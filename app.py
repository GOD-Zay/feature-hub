import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Any, Dict, List

import webview

from core.registry import FeatureRegistry
from core.runner import ScriptRunner

BASE_DIR = Path(__file__).resolve().parent


class FeatureHubAPI:
    """Exposed to the frontend via window.pywebview.api.*

    Note: All internal objects MUST start with '_' so pywebview does not
    introspect them (especially the WinForms/WebView2 window object).
    """

    def __init__(self):
        self._window = None
        self._registry = FeatureRegistry(BASE_DIR)
        self._runner = ScriptRunner(
            on_log=self._push_log,
            on_state_change=self._push_state,
        )

    def _bind_window(self, window) -> None:
        self._window = window

    def _eval_js(self, code: str) -> None:
        if self._window is not None:
            try:
                self._window.evaluate_js(code)
            except Exception:
                pass

    def _push_log(self, entry: Dict[str, Any]) -> None:
        payload = json.dumps(entry, ensure_ascii=False)
        self._eval_js(f"window.__onLog && window.__onLog({payload})")

    def _push_state(self, state: Dict[str, Any]) -> None:
        payload = json.dumps(state, ensure_ascii=False)
        self._eval_js(f"window.__onStateChange && window.__onStateChange({payload})")

    def _probe_toggles_async(self, features: List[Dict[str, Any]]) -> None:
        """Probe live system state of toggle features in parallel background threads."""
        def _probe_one(feat: Dict[str, Any]):
            probed = self._runner.probe_toggle_status(feat)
            if probed is not None:
                self._registry.set_toggle_state(feat["id"], probed)
                self._push_state({"featureId": feat["id"], "enabled": probed})

        for f in features:
            if f.get("type") == "toggle" and f.get("scripts", {}).get("status"):
                threading.Thread(target=_probe_one, args=(f,), daemon=True).start()

    def get_initial_data(self) -> Dict[str, Any]:
        features = self._registry.reload()
        running_ids = set(self._runner.get_running_ids())
        for f in features:
            f["running"] = f["id"] in running_ids
            if f["type"] == "service":
                f["enabled"] = f["id"] in running_ids

        # Kick off non-blocking background status probes so UI renders immediately
        self._probe_toggles_async(features)

        return {
            "features": features,
            "logs": self._runner.get_logs(),
            "theme": self._registry.state.get("theme", "dark"),
            "featuresDir": str(self._registry.features_dir),
            "history": self._registry.state.get("history", [])[:20],
        }

    def reload_features(self) -> List[Dict[str, Any]]:
        data = self.get_initial_data()
        return data["features"]

    def run_action(self, feature_id: str, param_values: Dict[str, Any] = None) -> Dict[str, Any]:
        feat = self._registry.get_feature(feature_id)
        if not feat:
            return {"ok": False, "error": "功能不存在"}
        if param_values is not None:
            self._registry.set_param_values(feature_id, param_values)
        saved_params = self._registry.state.get("params", {}).get(feature_id, {})

        def _done(success: bool, code: int):
            self._registry.record_history(feature_id, feat["name"], "运行", success)

        started = self._runner.run_script_async(feat, "run", saved_params, on_complete=_done)
        return {"ok": started}

    def toggle_feature(self, feature_id: str, target_state: bool, param_values: Dict[str, Any] = None) -> Dict[str, Any]:
        feat = self._registry.get_feature(feature_id)
        if not feat:
            return {"ok": False, "error": "功能不存在"}
        if param_values is not None:
            self._registry.set_param_values(feature_id, param_values)
        saved_params = self._registry.state.get("params", {}).get(feature_id, {})

        if feat["type"] == "service":
            if target_state:
                def _on_service_exit(success: bool, code: int):
                    self._registry.set_toggle_state(feature_id, False)
                    self._push_state({"featureId": feature_id, "running": False, "enabled": False})

                started = self._runner.run_script_async(feat, "run", saved_params, on_complete=_on_service_exit)
                if started:
                    self._registry.set_toggle_state(feature_id, True)
                    self._registry.record_history(feature_id, feat["name"], "启动服务", True)
                    self._push_state({"featureId": feature_id, "running": True, "enabled": True})
                return {"ok": started, "enabled": started}
            else:
                stopped = self._runner.stop_feature(feature_id, feat["name"])
                self._registry.set_toggle_state(feature_id, False)
                self._registry.record_history(feature_id, feat["name"], "停止服务", True)
                self._push_state({"featureId": feature_id, "running": False, "enabled": False})
                return {"ok": True, "enabled": False, "stopped": stopped}

        # Standard toggle (on / off scripts)
        script_key = "on" if target_state else "off"

        def _done(success: bool, code: int):
            final_state = target_state if success else (not target_state)
            probed = self._runner.probe_toggle_status(feat)
            if probed is not None:
                final_state = probed
            self._registry.set_toggle_state(feature_id, final_state)
            self._registry.record_history(feature_id, feat["name"], "开启" if target_state else "关闭", success)
            self._push_state({"featureId": feature_id, "running": False, "enabled": final_state})

        started = self._runner.run_script_async(feat, script_key, saved_params, on_complete=_done)
        return {"ok": started}

    def stop_feature(self, feature_id: str) -> Dict[str, Any]:
        feat = self._registry.get_feature(feature_id)
        name = feat["name"] if feat else feature_id
        stopped = self._runner.stop_feature(feature_id, name)
        return {"ok": stopped}

    def save_params(self, feature_id: str, param_values: Dict[str, Any]) -> Dict[str, Any]:
        self._registry.set_param_values(feature_id, param_values)
        return {"ok": True}

    def toggle_favorite(self, feature_id: str) -> Dict[str, Any]:
        is_fav = self._registry.toggle_favorite(feature_id)
        return {"ok": True, "favorite": is_fav}

    def set_theme(self, theme: str) -> Dict[str, Any]:
        self._registry.set_theme(theme)
        return {"ok": True}

    def clear_logs(self) -> Dict[str, Any]:
        self._runner.clear_logs()
        return {"ok": True}

    def open_feature_folder(self, feature_id: str = "") -> Dict[str, Any]:
        if feature_id:
            feat = self._registry.get_feature(feature_id)
            target = feat["dir"] if feat else str(self._registry.features_dir)
        else:
            target = str(self._registry.features_dir)
        os.startfile(target)
        return {"ok": True}

    def edit_feature_script(self, feature_id: str) -> Dict[str, Any]:
        feat = self._registry.get_feature(feature_id)
        if not feat:
            return {"ok": False, "error": "功能不存在"}
        scripts = feat.get("scripts", {})
        first_script = scripts.get("run") or scripts.get("on") or next(iter(scripts.values()), None)
        if not first_script:
            os.startfile(feat["dir"])
            return {"ok": True}
        script_path = str(Path(feat["dir"]) / first_script)
        subprocess.Popen(["notepad.exe", script_path])
        return {"ok": True}

    def pick_script_file(self) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "path": ""}
        desktop = str(Path(os.path.expanduser("~")) / "Desktop")
        file_types = ("脚本文件 (*.bat;*.cmd;*.ps1;*.py)", "所有文件 (*.*)")
        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=desktop if os.path.exists(desktop) else "",
            allow_multiple=False,
            file_types=file_types,
        )
        if result and len(result) > 0:
            p = Path(result[0])
            return {"ok": True, "path": str(p), "stem": p.stem, "filename": p.name}
        return {"ok": False, "path": ""}

    def scan_desktop_scripts(self) -> List[Dict[str, str]]:
        return self._registry.scan_desktop_scripts()

    def import_feature(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            feat = self._registry.import_feature(
                name=payload.get("name", ""),
                description=payload.get("description", ""),
                category=payload.get("category", "已导入"),
                ftype=payload.get("type", "action"),
                admin=bool(payload.get("admin", False)),
                script_path=payload.get("scriptPath", ""),
                off_script_path=payload.get("offScriptPath", ""),
                icon=payload.get("icon", "terminal"),
                delete_original=bool(payload.get("deleteOriginal", False)),
            )
            return {"ok": True, "feature": feat}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def delete_feature(self, feature_id: str) -> Dict[str, Any]:
        if self._runner.is_running(feature_id):
            self._runner.stop_feature(feature_id)
        ok = self._registry.delete_feature(feature_id)
        return {"ok": ok}

    def _shutdown(self) -> None:
        self._runner.stop_all()


def main():
    api = FeatureHubAPI()
    ui_index = BASE_DIR / "ui" / "index.html"
    window = webview.create_window(
        title="FeatureHub · 个人功能库",
        url=ui_index.as_uri(),
        js_api=api,
        width=1140,
        height=760,
        min_size=(860, 580),
        background_color="#0f1117",
    )
    api._bind_window(window)
    window.events.closed += api._shutdown
    webview.start(debug=False)


if __name__ == "__main__":
    main()
