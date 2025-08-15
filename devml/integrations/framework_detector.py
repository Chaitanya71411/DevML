import sys
import importlib
from typing import Dict, Optional, Any


class FrameworkDetector:
    def __init__(self):
        self.detected_frameworks = self._detect_frameworks()

    def _detect_frameworks(self) -> Dict[str, bool]:
        """Detect available ML frameworks"""
        frameworks = {
            'torch': False,
            'tensorflow': False,
            'sklearn': False,
            'xgboost': False,
            'lightgbm': False,
            'catboost': False,
            'keras': False
        }

        for framework in frameworks:
            try:
                importlib.import_module(framework)
                frameworks[framework] = True
            except ImportError:
                pass

        return frameworks

    def get_framework_info(self) -> Dict[str, Any]:
        """Get detailed framework information"""
        info = {}

        for framework, available in self.detected_frameworks.items():
            if available:
                try:
                    module = importlib.import_module(framework)
                    version = getattr(module, '__version__', 'unknown')
                    info[framework] = {
                        'available': True,
                        'version': version
                    }
                except:
                    info[framework] = {
                        'available': True,
                        'version': 'unknown'
                    }

        return info

    def auto_log_model(self, model: Any) -> Optional[Dict[str, Any]]:
        """Automatically detect model type and extract metadata"""
        model_info = {
            'framework': 'unknown',
            'model_type': type(model).__name__,
            'parameters': None
        }

        # PyTorch detection
        if self.detected_frameworks['torch']:
            try:
                import torch
                if isinstance(model, torch.nn.Module):
                    model_info['framework'] = 'pytorch'
                    model_info['parameters'] = sum(p.numel() for p in model.parameters())
                    return model_info
            except:
                pass

        # TensorFlow/Keras detection
        if self.detected_frameworks['tensorflow']:
            try:
                import tensorflow as tf
                if isinstance(model, tf.keras.Model):
                    model_info['framework'] = 'tensorflow'
                    model_info['parameters'] = model.count_params()
                    return model_info
            except:
                pass

        # Scikit-learn detection
        if self.detected_frameworks['sklearn']:
            try:
                from sklearn.base import BaseEstimator
                if isinstance(model, BaseEstimator):
                    model_info['framework'] = 'sklearn'
                    return model_info
            except:
                pass

        return model_info

    def suggest_metrics(self, model: Any) -> list[str]:
        """Suggest relevant metrics based on model type"""
        model_info = self.auto_log_model(model)

        if model_info['framework'] == 'pytorch':
            return ['loss', 'accuracy', 'val_loss', 'val_accuracy']
        elif model_info['framework'] == 'tensorflow':
            return ['loss', 'accuracy', 'val_loss', 'val_accuracy']
        elif model_info['framework'] == 'sklearn':
            return ['accuracy', 'precision', 'recall', 'f1_score']
        else:
            return ['loss', 'accuracy']