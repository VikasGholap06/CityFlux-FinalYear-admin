"""
Configuration Management for CityFlux Vehicle Detection
Unified configuration loader and manager for all detection modules
"""

import yaml
import os
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Any, List, Optional, Union
import logging

logger = logging.getLogger(__name__)

@dataclass
class DetectionConfig:
    """Centralized configuration for vehicle detection"""
    
    # Model settings
    model_path: str = "yolov8n.pt"
    device: Union[int, str] = 0
    half_precision: bool = True
    
    # Detection thresholds
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.45
    max_detections: int = 1000
    input_size: int = 640
    
    # Module-specific settings
    module_name: str = "default"
    augment: bool = False
    multi_scale: bool = False
    
    # Vehicle classes
    vehicle_ids: List[int] = None
    class_mapping: Dict[int, str] = None
    
    # Counting settings
    smoothing_enabled: bool = True
    smoothing_method: str = "median"  # median, average, exponential, ceiling
    smoothing_window: int = 5
    smoothing_bias: float = 0.0
    
    # Performance settings
    skip_frames: int = 0
    batch_processing: bool = False
    use_threading: bool = True
    
    # Output settings
    draw_boxes: bool = True
    show_confidence: bool = True
    show_class_names: bool = True
    
    # Special settings
    partial_vehicle_boost: float = 0.0
    partial_min_conf: float = 0.12
    
    def __post_init__(self):
        """Set default values after initialization"""
        if self.vehicle_ids is None:
            self.vehicle_ids = [1, 2, 3, 5, 7]  # Default COCO vehicle IDs
            
        if self.class_mapping is None:
            self.class_mapping = {
                1: "bike",      # bicycle -> bike
                2: "car",       # car
                3: "bike",      # motorcycle -> bike
                5: "bus",       # bus
                7: "truck"      # truck
            }

class ConfigManager:
    """Configuration manager for loading and managing detection settings"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration manager
        
        Args:
            config_path: Path to YAML configuration file
        """
        if config_path is None:
            # Default to config file in same directory
            current_dir = Path(__file__).parent
            config_path = current_dir / "detection_config.yaml"
            
        self.config_path = Path(config_path)
        self._config_data = {}
        self._load_config()
        
    def _load_config(self):
        """Load configuration from YAML file"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self._config_data = yaml.safe_load(f)
                logger.info(f"Loaded configuration from {self.config_path}")
            else:
                logger.warning(f"Config file not found: {self.config_path}. Using defaults.")
                self._config_data = {}
        except Exception as e:
            logger.error(f"Error loading config: {e}. Using defaults.")
            self._config_data = {}
            
    def get_module_config(self, module_name: str) -> DetectionConfig:
        """
        Get configuration for specific module
        
        Args:
            module_name: Name of the module (parking_ai, main, server, webcam_server)
            
        Returns:
            DetectionConfig object with module-specific settings
        """
        config = DetectionConfig()
        config.module_name = module_name
        
        # Load global settings
        if 'model' in self._config_data:
            model_cfg = self._config_data['model']
            config.model_path = model_cfg.get('path', config.model_path)
            config.device = model_cfg.get('device', config.device)
            config.half_precision = model_cfg.get('half_precision', config.half_precision)
            
        if 'detection' in self._config_data:
            det_cfg = self._config_data['detection']
            config.confidence_threshold = det_cfg.get('confidence_threshold', config.confidence_threshold)
            config.iou_threshold = det_cfg.get('iou_threshold', config.iou_threshold)
            config.max_detections = det_cfg.get('max_detections', config.max_detections)
            config.input_size = det_cfg.get('input_size', config.input_size)
            
            # Module-specific overrides
            if 'modules' in det_cfg and module_name in det_cfg['modules']:
                module_cfg = det_cfg['modules'][module_name]
                config.confidence_threshold = module_cfg.get('confidence_threshold', config.confidence_threshold)
                config.iou_threshold = module_cfg.get('iou_threshold', config.iou_threshold)
                config.input_size = module_cfg.get('input_size', config.input_size)
                config.augment = module_cfg.get('augment', config.augment)
                config.multi_scale = module_cfg.get('multi_scale', config.multi_scale)
                config.partial_vehicle_boost = module_cfg.get('partial_vehicle_boost', config.partial_vehicle_boost)
                config.partial_min_conf = module_cfg.get('partial_min_conf', config.partial_min_conf)
        
        # Load class configuration
        if 'classes' in self._config_data:
            class_cfg = self._config_data['classes']
            config.vehicle_ids = class_cfg.get('vehicle_ids', config.vehicle_ids)
            config.class_mapping = class_cfg.get('class_mapping', config.class_mapping)
            
        # Load counting configuration
        if 'counting' in self._config_data:
            count_cfg = self._config_data['counting']
            if 'smoothing' in count_cfg:
                smooth_cfg = count_cfg['smoothing']
                config.smoothing_enabled = smooth_cfg.get('enabled', config.smoothing_enabled)
                config.smoothing_method = smooth_cfg.get('method', config.smoothing_method)
                config.smoothing_window = smooth_cfg.get('window_size', config.smoothing_window)
                
            # Module-specific smoothing
            if 'modules' in count_cfg and module_name in count_cfg['modules']:
                module_smooth = count_cfg['modules'][module_name]
                config.smoothing_method = module_smooth.get('method', config.smoothing_method)
                config.smoothing_window = module_smooth.get('window_size', config.smoothing_window)
                config.smoothing_bias = module_smooth.get('bias', config.smoothing_bias)
                
        # Load performance settings
        if 'performance' in self._config_data:
            perf_cfg = self._config_data['performance']
            config.skip_frames = perf_cfg.get('skip_frames', config.skip_frames)
            config.batch_processing = perf_cfg.get('batch_processing', config.batch_processing)
            config.use_threading = perf_cfg.get('use_threading', config.use_threading)
            
        # Load output settings  
        if 'output' in self._config_data:
            out_cfg = self._config_data['output']
            config.draw_boxes = out_cfg.get('draw_boxes', config.draw_boxes)
            config.show_confidence = out_cfg.get('show_confidence', config.show_confidence)
            config.show_class_names = out_cfg.get('show_class_names', config.show_class_names)
            
        return config
    
    def get_camera_config(self, camera_type: str = "usb") -> Dict[str, Any]:
        """Get camera configuration"""
        if 'camera' in self._config_data and camera_type in self._config_data['camera']:
            return self._config_data['camera'][camera_type]
        return {}
        
    def get_firebase_config(self) -> Dict[str, Any]:
        """Get Firebase configuration"""
        return self._config_data.get('firebase', {})
        
    def get_anpr_config(self) -> Dict[str, Any]:
        """Get ANPR configuration"""
        return self._config_data.get('anpr', {})
        
    def reload_config(self):
        """Reload configuration from file"""
        self._load_config()
        logger.info("Configuration reloaded")

# Global config manager instance
_config_manager = None

def get_config_manager() -> ConfigManager:
    """Get global configuration manager instance"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager()
    return _config_manager

def get_detection_config(module_name: str) -> DetectionConfig:
    """
    Convenience function to get detection config for a module
    
    Args:
        module_name: Name of the module (parking_ai, main, server, webcam_server)
        
    Returns:
        DetectionConfig object with module-specific settings
    """
    return get_config_manager().get_module_config(module_name)

# Example usage functions for backward compatibility
def get_parking_ai_config() -> DetectionConfig:
    """Get configuration for parking_ai module"""
    return get_detection_config("parking_ai")

def get_main_config() -> DetectionConfig:
    """Get configuration for main module"""
    return get_detection_config("main")

def get_server_config() -> DetectionConfig:
    """Get configuration for server module"""
    return get_detection_config("server")

def get_webcam_server_config() -> DetectionConfig:
    """Get configuration for webcam_server module"""
    return get_detection_config("webcam_server")

if __name__ == "__main__":
    # Test configuration loading
    config_manager = ConfigManager()
    
    print("Testing configuration loading...")
    
    for module in ["parking_ai", "main", "server", "webcam_server"]:
        config = config_manager.get_module_config(module)
        print(f"\n{module} config:")
        print(f"  Confidence: {config.confidence_threshold}")
        print(f"  IoU: {config.iou_threshold}")
        print(f"  Input size: {config.input_size}")
        print(f"  Augment: {config.augment}")
        print(f"  Multi-scale: {config.multi_scale}")
        print(f"  Smoothing: {config.smoothing_method} (window: {config.smoothing_window})")
        
    print("\nConfiguration loading test completed!")