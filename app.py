import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import webview

from core.registry import FeatureRegistry
from core.runner import ScriptRunner

BASE_DIR = Path(__file__).resolve().parent


class FeatureHubAPI:
    """Exposed to the frontend via window.pywebview.api.*"""

    def __init__(self):
        self.window = None
        self.registry = FeatureRegistry(BASE_DIR)
        self.runner = ScriptRunner(
            on_log=self._push_log,
            on_state_change=self._push_state,
        )

    def bind_window(self, window) -> None:
        self.window = window

    def _eval_js(self, code: str) -> None:
        if self.window is not None:
            try:
                self.window.evaluate_js(code)
            except Exception:
                pass

    def _push_log(self, entry: Dict[str, Any]) -> None:
        payload = json.dumps(entry, ensure_ascii=False)
        self._eval_js(f"window.__onLog && window.__onLog({payload})")

    def _push_state(self, state: Dict[str, Any]) -> None:
        payload = json.dumps(state, ensure_ascii=False)
        self._eval_js(f"window.__onStateChange && window.__onStateChange({payload})")

    def get_initial_data(self) -> Dict[str, Any]:
        features = self.registry.reload()
        running_ids = set(self.runner.get_running_ids())
        for f in features:
            f["running"] = f["id"] in running_ids
            if f["type"] == "toggle":
                probed = self.runner.probe_toggle_status(f)
                if probed is not None:
                    f["enabled"] = probed
                    self.registry.set_toggle_state(f["id"], probed)
            elif f["type"] == "service":
                f["enabled"] = f["id"] in running_ids
        return {
            "features": features,
            "logs": self.runner.get_logs(),
            "theme": self.registry.state.get("theme", "dark"),
            "featuresDir": str(self.registry.features_dir),
            "history": self.registry.state.get("history", [])[:20],
        }

    def reload_features(self) -> List[Dict[str, Any]]:
        data = self.get_initial_data()
        return data["features"]

    def run_action(self, feature_id: str, param_values: Dict[str, Any] = None) -> Dict[str, Any]:
        feat = self.registry.get_feature(feature_id)
        if not feat:
            return {"ok": False, "error": "功能不存在"}
        if param_values is not None:
            self.registry.set_param_values(feature_id, param_values)
        saved_params = self.registry.state.get("params", {}).get(feature_id, {})

        def _done(success: bool, code: int):
            self.registry.record_history(feature_id, feat["name"], "运行", success)

        started = self.runner.run_script_async(feat, "run", saved_params, on_complete=_done)
        return {"ok": started}

    def toggle_feature(self, feature_id: str, target_state: bool, param_values: Dict[str, Any] = None) -> Dict[str, Any]:
        feat = self.registry.get_feature(feature_id)
        if not feat:
            return {"ok": False, "error": "功能不存在"}
        if param_values is not None:
            self.registry.set_param_values(feature_id, param_values)
        saved_params = self.registry.state.get("params", {}).get(feature_id, {})

        if feat["type"] == "service":
            if target_state:
                def _on_service_exit(success: bool, code: int):
                    self.registry.set_toggle_state(feature_id, False)
                    self._push_state({"featureId": feature_id, "running": False, "enabled": False})

                started = self.runner.run_script_async(feat, "run", saved_params, on_complete=_on_service_exit)
                if started:
                    self.registry.set_toggle_state(feature_id, True)
                    self.registry.record_history(feature_id, feat["name"], "启动服务", True)
                    self._push_state({"featureId": feature_id, "running": True, "enabled": True})
                return {"ok": started, "enabled": started}
            else:
                stopped = self.runner.stop_feature(feature_id, feat["name"])
                self.registry.set_toggle_state(feature_id, False)
                self.registry.record_history(feature_id, feat["name"], "停止服务", True)
                self._push_state({"featureId": feature_id, "running": False, "enabled": False})
                return {"ok": True, "enabled": False, "stopped": stopped}

        # Standard toggle (on / off scripts)
        script_key = "on" if target_state else "off"

        def _done(success: bool, code: int):
            final_state = target_state if success else (not target_state)
            probed = self.runner.probe_toggle_status(feat)
            if probed is not None:
                final_state = probed
            self.registry.set_toggle_state(feature_id, final_state)
            self.registry.record_history(feature_id, feat["name"], "开启" if target_state else "关闭", success)
            self._push_state({"featureId": feature_id, "running": False, "enabled": final_state})

        started = self.runner.run_script_async(feat, script_key, saved_params, on_complete=_done)
        return {"ok": started}

    def stop_feature(self, feature_id: str) -> Dict[str, Any]:
        feat = self.registry.get_feature(feature_id)
        name = feat["name"] if feat else feature_id
        stopped = self.runner.stop_feature(feature_id, name)
        return {"ok": stopped}

    def save_params(self, feature_id: str, param_values: Dict[str, Any]) -> Dict[str, Any]:
        self.registry.set_param_values(feature_id, param_values)
        return {"ok": True}

    def toggle_favorite(self, feature_id: str) -> Dict[str, Any]:
        is_fav = self.registry.toggle_favorite(feature_id)
        return {"ok": True, "favorite": is_fav}

    def set_theme(self, theme: str) -> Dict[str, Any]:
        self.registry.set_theme(theme)
        return {"ok": True}

    def clear_logs(self) -> Dict[str, Any]:
        self.runner.clear_logs()
        return {"ok": True}

    def open_feature_folder(self, feature_id: str = "") -> Dict[str, Any]:
        if feature_id:
            feat = self.registry.get_feature(feature_id)
            target = feat["dir"] if feat else str(self.registry.features_dir)
        else:
            target = str(self.registry.features_dir)
        os.startfile(target)
        return {"ok": True}

    def edit_feature_script(self, feature_id: str) -> Dict[str, Any]:
        feat = self.registry.get_feature(feature_id)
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
        if not self.window:
            return {"ok": False, "path": ""}
        desktop = str(Path(os.path.expanduser("~")) / "Desktop")
        file_types = ("脚本文件 (*.bat;*.cmd;*.ps1;*.py)", "所有文件 (*.*)")
        result = self.window.create_file_dialog(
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
        return self.registry.scan_desktop_scripts()

    def import_feature(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            feat = self.registry.import_feature(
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
        if self.runner.is_running(feature_id):
            self.runner.stop_feature(feature_id)
        ok = self.registry.delete_feature(feature_id)
        return {"ok": ok}

    def shutdown(self) -> None:
        self.runner.stop_all()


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
    api.bind_window(window)
    window.events.closed += api.shutdown
    webview.start(debug=False)


if __name__ == "__main__":
    main()
