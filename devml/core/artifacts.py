import os
import shutil
import pickle
import json
from pathlib import Path
from typing import Any, Dict, Optional
import uuid
import sys


class ArtifactManager:
    def __init__(self, experiment_id: str):
        self.experiment_id = experiment_id
        self.artifacts_dir = Path.cwd() / ".devml" / "artifacts" / experiment_id
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_file = self.artifacts_dir / "manifest.json"
        self.manifest = self._load_manifest()

    def _load_manifest(self) -> Dict:
        """Load artifact manifest"""
        if self.manifest_file.exists():
            with open(self.manifest_file, 'r') as f:
                return json.load(f)
        return {"artifacts": {}}

    def _save_manifest(self):
        """Save artifact manifest"""
        with open(self.manifest_file, 'w') as f:
            json.dump(self.manifest, f, indent=2)

    def log_model(self, model: Any, name: str = "model", metadata: Optional[Dict] = None):
        """Log a model artifact with robust error handling"""
        artifact_id = str(uuid.uuid4())[:8]

        # Try to pickle the model
        try:
            artifact_path = self.artifacts_dir / f"{name}_{artifact_id}.pkl"
            with open(artifact_path, 'wb') as f:
                pickle.dump(model, f)

            # Update manifest
            self.manifest["artifacts"][name] = {
                "id": artifact_id,
                "type": "model",
                "path": str(artifact_path.name),
                "size": artifact_path.stat().st_size,
                "metadata": metadata or {},
                "storage_method": "pickle"
            }

            self._save_manifest()
            print(f"💾 Logged model '{name}' ({artifact_path.stat().st_size} bytes)")

        except (pickle.PicklingError, AttributeError, TypeError) as e:
            # Fallback: save model info as JSON
            print(f"⚠️  Could not pickle model: {e}")
            print(f"📝 Using fallback method - saving model info as JSON")

            # Extract what we can from the model
            model_info = {
                "model_type": type(model).__name__,
                "model_module": getattr(type(model), '__module__', 'unknown'),
                "metadata": metadata or {}
            }

            # Try to get useful attributes
            try:
                if hasattr(model, '__dict__'):
                    model_attrs = {}
                    for key, value in model.__dict__.items():
                        try:
                            # Only include serializable attributes
                            json.dumps(value)
                            model_attrs[key] = value
                        except (TypeError, ValueError):
                            model_attrs[key] = str(value)
                    model_info["attributes"] = model_attrs
            except:
                pass

            # Save as JSON
            json_path = self.artifacts_dir / f"{name}_{artifact_id}.json"
            with open(json_path, 'w') as f:
                json.dump(model_info, f, indent=2)

            # Update manifest
            self.manifest["artifacts"][name] = {
                "id": artifact_id,
                "type": "model_info",
                "path": str(json_path.name),
                "size": json_path.stat().st_size,
                "metadata": metadata or {},
                "storage_method": "json_fallback",
                "note": "Model could not be pickled, saved metadata instead"
            }

            self._save_manifest()
            print(f"📝 Logged model info as JSON '{name}' ({json_path.stat().st_size} bytes)")

    def log_file(self, file_path: str, name: Optional[str] = None):
        """Log a file artifact"""
        source_path = Path(file_path)
        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        name = name or source_path.name
        artifact_id = str(uuid.uuid4())[:8]
        dest_path = self.artifacts_dir / f"{name}_{artifact_id}{source_path.suffix}"

        # Copy file
        shutil.copy2(source_path, dest_path)

        # Update manifest
        self.manifest["artifacts"][name] = {
            "id": artifact_id,
            "type": "file",
            "path": str(dest_path.name),
            "size": dest_path.stat().st_size,
            "original_path": str(source_path)
        }

        self._save_manifest()

        print(f"📁 Logged file '{name}' ({dest_path.stat().st_size} bytes)")

    def log_text(self, text: str, name: str):
        """Log text content"""
        artifact_id = str(uuid.uuid4())[:8]
        artifact_path = self.artifacts_dir / f"{name}_{artifact_id}.txt"

        with open(artifact_path, 'w', encoding='utf-8') as f:
            f.write(text)

        self.manifest["artifacts"][name] = {
            "id": artifact_id,
            "type": "text",
            "path": str(artifact_path.name),
            "size": len(text.encode('utf-8'))
        }

        self._save_manifest()

        print(f"📝 Logged text '{name}' ({len(text)} chars)")

    def list_artifacts(self) -> Dict:
        """List all artifacts"""
        return self.manifest["artifacts"]

    def get_artifact_path(self, name: str) -> Optional[Path]:
        """Get path to artifact"""
        if name in self.manifest["artifacts"]:
            return self.artifacts_dir / self.manifest["artifacts"][name]["path"]
        return None

    def load_model(self, name: str) -> Optional[Any]:
        """Load a model artifact"""
        artifact_info = self.manifest["artifacts"].get(name)
        if not artifact_info:
            return None

        artifact_path = self.get_artifact_path(name)
        if not artifact_path or not artifact_path.exists():
            return None

        # Load based on storage method
        if artifact_info.get("storage_method") == "pickle":
            try:
                with open(artifact_path, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                print(f"❌ Could not load pickled model: {e}")
                return None
        elif artifact_info.get("storage_method") == "json_fallback":
            try:
                with open(artifact_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"❌ Could not load model info: {e}")
                return None

        return None