import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class FeatureRegistry:
    """Discovers, validates, persists state for, and imports features."""

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.features_dir = base_dir / "features"
        self.data_dir = base_dir / "data"
        self.state_file = self.data_dir / "state.json"

        self.features_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.state: Dict[str, Any] = self._load_state()
        self.features: Dict[str, Dict[str, Any]] = {}
        self.reload()

    def _load_state(self) -> Dict[str, Any]:
        default_state = {
            "toggles": {},
            "params": {},
            "favorites": [],
            "history": [],
            "theme": "dark",
        }
        if not self.state_file.exists():
            return default_state
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in default_state.items():
                data.setdefault(k, v)
            return data
        except Exception:
            return default_state

    def save_state(self) -> None:
        tmp_path = self.state_file.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.state_file)

    def reload(self) -> List[Dict[str, Any]]:
        """Scan features/ directory and load all valid feature.json manifests."""
        loaded: Dict[str, Dict[str, Any]] = {}
        if not self.features_dir.exists():
            self.features = {}
            return []

        for entry in sorted(self.features_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir() or entry.name.startswith("_") or entry.name.startswith("."):
                continue
            manifest_path = entry / "feature.json"
            if not manifest_path.exists():
                continue
            try:
                with open(manifest_path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
                fid = manifest.get("id") or entry.name
                feature = {
                    "id": fid,
                    "name": manifest.get("name", fid),
                    "description": manifest.get("description", ""),
                    "category": manifest.get("category", "未分类"),
                    "icon": manifest.get("icon", "terminal"),
                    "type": manifest.get("type", "action"),  # action | toggle | service
                    "admin": bool(manifest.get("admin", False)),
                    "scripts": manifest.get("scripts", {}),
                    "params": manifest.get("params", []),
                    "dir": str(entry),
                    "order": manifest.get("order", 100),
                }
                loaded[fid] = feature
            except Exception as e:
                print(f"[Registry] Failed to load {manifest_path}: {e}")

        self.features = loaded
        return self.list_features()

    def get_feature(self, feature_id: str) -> Optional[Dict[str, Any]]:
        return self.features.get(feature_id)

    def list_features(self) -> List[Dict[str, Any]]:
        favorites = set(self.state.get("favorites", []))
        saved_params = self.state.get("params", {})
        toggles = self.state.get("toggles", {})

        items = []
        for fid, feat in self.features.items():
            # Merge default params with saved values
            param_values = {}
            for p in feat.get("params", []):
                key = p.get("key")
                if key:
                    param_values[key] = saved_params.get(fid, {}).get(key, p.get("default", ""))

            items.append({
                **feat,
                "favorite": fid in favorites,
                "enabled": bool(toggles.get(fid, False)),
                "paramValues": param_values,
            })

        items.sort(key=lambda x: (not x["favorite"], x.get("order", 100), x["name"].lower()))
        return items

    def set_toggle_state(self, feature_id: str, enabled: bool) -> None:
        self.state.setdefault("toggles", {})[feature_id] = bool(enabled)
        self.save_state()

    def set_param_values(self, feature_id: str, values: Dict[str, Any]) -> None:
        self.state.setdefault("params", {})[feature_id] = values
        self.save_state()

    def toggle_favorite(self, feature_id: str) -> bool:
        favs = self.state.setdefault("favorites", [])
        if feature_id in favs:
            favs.remove(feature_id)
            is_fav = False
        else:
            favs.append(feature_id)
            is_fav = True
        self.save_state()
        return is_fav

    def set_theme(self, theme: str) -> None:
        self.state["theme"] = theme
        self.save_state()

    def record_history(self, feature_id: str, feature_name: str, action: str, success: bool) -> None:
        history = self.state.setdefault("history", [])
        history.insert(0, {
            "id": feature_id,
            "name": feature_name,
            "action": action,
            "success": success,
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        self.state["history"] = history[:50]
        self.save_state()

    @staticmethod
    def _slugify(name: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip()).strip("_").lower()
        if not slug:
            slug = f"feat_{int(time.time())}"
        return slug

    def import_feature(
        self,
        name: str,
        description: str,
        category: str,
        ftype: str,
        admin: bool,
        script_path: str,
        off_script_path: str = "",
        icon: str = "terminal",
        delete_original: bool = False,
    ) -> Dict[str, Any]:
        """Import one (or two for toggle) existing script files into features/."""
        src = Path(script_path)
        if not src.exists() or not src.is_file():
            raise FileNotFoundError(f"找不到脚本文件: {script_path}")

        base_id = self._slugify(src.stem)
        fid = base_id
        counter = 2
        while (self.features_dir / fid).exists():
            fid = f"{base_id}_{counter}"
            counter += 1

        target_dir = self.features_dir / fid
        target_dir.mkdir(parents=True, exist_ok=True)

        scripts: Dict[str, str] = {}
        if ftype == "toggle":
            on_dest = target_dir / f"on{src.suffix.lower()}"
            shutil.copy2(src, on_dest)
            scripts["on"] = on_dest.name

            if off_script_path:
                off_src = Path(off_script_path)
                if not off_src.exists():
                    shutil.rmtree(target_dir, ignore_errors=True)
                    raise FileNotFoundError(f"找不到关闭脚本文件: {off_script_path}")
                off_dest = target_dir / f"off{off_src.suffix.lower()}"
                shutil.copy2(off_src, off_dest)
                scripts["off"] = off_dest.name
                if delete_original:
                    try:
                        off_src.unlink()
                    except Exception:
                        pass
        else:
            run_dest = target_dir / f"run{src.suffix.lower()}"
            shutil.copy2(src, run_dest)
            scripts["run"] = run_dest.name

        if delete_original:
            try:
                src.unlink()
            except Exception:
                pass

        manifest = {
            "id": fid,
            "name": name.strip() or src.stem,
            "description": description.strip() or f"导入自 {src.name}",
            "category": category.strip() or "已导入",
            "icon": icon or "terminal",
            "type": ftype,
            "admin": bool(admin),
            "scripts": scripts,
            "params": [],
        }
        with open(target_dir / "feature.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)

        self.reload()
        return self.get_feature(fid) or manifest

    def delete_feature(self, feature_id: str) -> bool:
        feat = self.features.get(feature_id)
        if not feat:
            return False
        feat_dir = Path(feat["dir"])
        if feat_dir.exists() and self.features_dir in feat_dir.parents:
            shutil.rmtree(feat_dir, ignore_errors=True)
        self.state.get("toggles", {}).pop(feature_id, None)
        self.state.get("params", {}).pop(feature_id, None)
        favs = self.state.get("favorites", [])
        if feature_id in favs:
            favs.remove(feature_id)
        self.save_state()
        self.reload()
        return True

    def scan_desktop_scripts(self) -> List[Dict[str, str]]:
        """Scan user's Desktop for .bat, .cmd, .ps1 files for quick import."""
        desktop = Path(os.path.expanduser("~")) / "Desktop"
        results = []
        if not desktop.exists():
            return results
        exts = {".bat", ".cmd", ".ps1"}
        for p in sorted(desktop.iterdir(), key=lambda x: x.name.lower()):
            if p.is_file() and p.suffix.lower() in exts:
                results.append({
                    "name": p.stem,
                    "filename": p.name,
                    "path": str(p),
                    "ext": p.suffix.lower(),
                })
        return results
