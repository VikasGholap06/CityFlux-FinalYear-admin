#!/usr/bin/env python3
"""
CityFlux YOLO Training Script
Enhanced training pipeline for vehicle counting with comprehensive monitoring and validation
"""

import os
import sys
import yaml
import argparse
from pathlib import Path
import logging
import time
from typing import Dict, Any, Optional
import torch
import wandb
from datetime import datetime

# Add project root to path
current_dir = Path(__file__).parent
project_root = current_dir.parent
sys.path.append(str(project_root))

try:
    from ultralytics import YOLO
    from ultralytics.utils import LOGGER
except ImportError:
    print("ERROR: ultralytics not installed. Please install with: pip install ultralytics")
    sys.exit(1)

# Try importing optional dependencies
try:
    import wandb
    WANDB_AVAILABLE = True
except ImportError:
    WANDB_AVAILABLE = False
    
# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('training.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CityFluxTrainer:
    """Enhanced YOLO trainer for CityFlux vehicle detection"""
    
    def __init__(self, config_path: str, run_name: Optional[str] = None):
        """
        Initialize trainer
        
        Args:
            config_path: Path to training configuration YAML
            run_name: Optional run name for experiment tracking
        """
        self.config_path = Path(config_path)
        self.run_name = run_name or f"cityflux_train_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Load configuration
        self.config = self._load_config()
        
        # Setup paths
        self.setup_paths()
        
        # Initialize model
        self.model = None
        
        # Initialize logging
        self.setup_logging()
        
    def _load_config(self) -> Dict[str, Any]:
        """Load training configuration from YAML file"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded configuration from {self.config_path}")
            return config
        except Exception as e:
            logger.error(f"Error loading config from {self.config_path}: {e}")
            raise
            
    def setup_paths(self):
        """Setup training directories and paths"""
        self.project_dir = Path(self.config.get('project', '../logs/experiments'))
        self.run_dir = self.project_dir / self.run_name
        
        # Create directories
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / 'weights').mkdir(exist_ok=True)
        (self.run_dir / 'plots').mkdir(exist_ok=True)
        
        logger.info(f"Experiment directory: {self.run_dir}")
        
    def setup_logging(self):
        """Setup experiment tracking (W&B, TensorBoard)"""
        # Save config to run directory
        config_save_path = self.run_dir / 'training_config.yaml'
        with open(config_save_path, 'w') as f:
            yaml.dump(self.config, f, indent=2)
            
        # Initialize W&B if available and enabled
        if WANDB_AVAILABLE and self.config.get('wandb', {}).get('enabled', False):
            try:
                wandb_config = self.config.get('wandb', {})
                wandb.init(
                    project=wandb_config.get('project', 'cityflux-vehicle-detection'),
                    name=self.run_name,
                    config=self.config,
                    dir=str(self.run_dir)
                )
                logger.info("Initialized Weights & Biases logging")
            except Exception as e:
                logger.warning(f"Failed to initialize W&B: {e}")
                
    def validate_dataset(self) -> bool:
        """Validate dataset structure and contents"""
        data_config = self.config.get('data')
        if not data_config:
            logger.error("No dataset configuration found")
            return False
            
        # Resolve dataset path
        dataset_path = Path(data_config)
        if not dataset_path.is_absolute():
            dataset_path = self.config_path.parent / dataset_path
            
        if not dataset_path.exists():
            logger.error(f"Dataset config file not found: {dataset_path}")
            return False
            
        # Load dataset config
        with open(dataset_path, 'r') as f:
            dataset_config = yaml.safe_load(f)
            
        # Validate required fields
        required_fields = ['path', 'train', 'val', 'nc', 'names']
        for field in required_fields:
            if field not in dataset_config:
                logger.error(f"Missing required field in dataset config: {field}")
                return False
                
        # Validate paths exist
        dataset_root = Path(dataset_config['path'])
        if not dataset_root.is_absolute():
            dataset_root = dataset_path.parent / dataset_root
            
        train_path = dataset_root / dataset_config['train']
        val_path = dataset_root / dataset_config['val']
        
        if not train_path.exists():
            logger.error(f"Training images path does not exist: {train_path}")
            return False
            
        if not val_path.exists():
            logger.error(f"Validation images path does not exist: {val_path}")
            return False
            
        # Count images
        train_images = list(train_path.glob('*.jpg')) + list(train_path.glob('*.png'))
        val_images = list(val_path.glob('*.jpg')) + list(val_path.glob('*.png'))
        
        logger.info(f"Dataset validation passed:")
        logger.info(f"  Training images: {len(train_images)}")
        logger.info(f"  Validation images: {len(val_images)}")
        logger.info(f"  Classes: {dataset_config['nc']}")
        
        if len(train_images) == 0:
            logger.warning("No training images found! Training will fail.")
            return False
            
        if len(val_images) == 0:
            logger.warning("No validation images found! Using train set for validation.")
            
        return True
        
    def initialize_model(self):
        """Initialize YOLO model"""
        model_path = self.config.get('model', 'yolov8n.pt')
        
        try:
            self.model = YOLO(model_path)
            logger.info(f"Initialized model: {model_path}")
            
            # Log model info
            if hasattr(self.model, 'model') and hasattr(self.model.model, 'model'):
                model_size = sum(p.numel() for p in self.model.model.parameters())
                logger.info(f"Model parameters: {model_size:,}")
                
        except Exception as e:
            logger.error(f"Failed to initialize model {model_path}: {e}")
            raise
            
    def train(self):
        """Execute training with comprehensive monitoring"""
        if not self.validate_dataset():
            logger.error("Dataset validation failed. Cannot proceed with training.")
            return False
            
        self.initialize_model()
        
        # Prepare training arguments
        train_args = self._prepare_training_args()
        
        logger.info("Starting training...")
        logger.info(f"Training arguments: {train_args}")
        
        try:
            start_time = time.time()
            
            # Start training
            results = self.model.train(**train_args)
            
            end_time = time.time()
            training_time = end_time - start_time
            
            logger.info(f"Training completed successfully in {training_time:.2f} seconds")
            
            # Log final results
            self._log_results(results, training_time)
            
            # Export model if requested
            self._export_model()
            
            return True
            
        except Exception as e:
            logger.error(f"Training failed: {e}")
            return False
            
    def _prepare_training_args(self) -> Dict[str, Any]:
        """Prepare training arguments from configuration"""
        args = {}
        
        # Core training parameters
        core_params = [
            'data', 'epochs', 'batch', 'imgsz', 'device',
            'optimizer', 'lr0', 'lrf', 'momentum', 'weight_decay',
            'warmup_epochs', 'warmup_momentum', 'warmup_bias_lr'
        ]
        
        for param in core_params:
            if param in self.config:
                args[param] = self.config[param]
                
        # Augmentation parameters
        aug_params = [
            'hsv_h', 'hsv_s', 'hsv_v', 'degrees', 'translate', 'scale',
            'shear', 'perspective', 'flipud', 'fliplr', 'mosaic', 'mixup', 'copy_paste'
        ]
        
        for param in aug_params:
            if param in self.config:
                args[param] = self.config[param]
                
        # Loss and model parameters
        model_params = ['box', 'cls', 'dfl', 'dropout', 'iou', 'conf']
        for param in model_params:
            if param in self.config:
                args[param] = self.config[param]
                
        # Training control parameters
        control_params = [
            'val', 'save_period', 'save', 'exist_ok', 'pretrained', 'verbose',
            'seed', 'deterministic', 'single_cls', 'rect', 'cos_lr', 'close_mosaic',
            'resume', 'amp', 'fraction', 'profile', 'freeze', 'multi_scale'
        ]
        
        for param in control_params:
            if param in self.config:
                args[param] = self.config[param]
                
        # Set project and name for output
        args['project'] = str(self.run_dir.parent)
        args['name'] = self.run_name
        
        return args
        
    def _log_results(self, results, training_time: float):
        """Log training results and metrics"""
        logger.info("Training Results:")
        logger.info(f"  Total training time: {training_time:.2f} seconds")
        
        # Log to W&B if available
        if WANDB_AVAILABLE and wandb.run:
            wandb.log({
                'training_time_seconds': training_time,
                'training_completed': True
            })
            
        # Save results summary
        results_file = self.run_dir / 'training_summary.txt'
        with open(results_file, 'w') as f:
            f.write(f"CityFlux Vehicle Detection Training Summary\\n")
            f.write(f"{'='*50}\\n")
            f.write(f"Run Name: {self.run_name}\\n")
            f.write(f"Training Time: {training_time:.2f} seconds\\n")
            f.write(f"Configuration: {self.config_path}\\n")
            f.write(f"Completed: {datetime.now().isoformat()}\\n")
            
    def _export_model(self):
        """Export trained model in different formats"""
        export_config = self.config.get('export', {})
        if not export_config.get('enabled', False):
            return
            
        formats = export_config.get('formats', ['onnx'])
        
        logger.info(f"Exporting model in formats: {formats}")
        
        try:
            # Get the best model weights
            best_weights = self.run_dir / 'weights' / 'best.pt'
            if not best_weights.exists():
                logger.warning("Best weights not found, using last weights")
                best_weights = self.run_dir / 'weights' / 'last.pt'
                
            if best_weights.exists():
                export_model = YOLO(str(best_weights))
                
                for fmt in formats:
                    try:
                        export_model.export(format=fmt, imgsz=self.config.get('imgsz', 640))
                        logger.info(f"Exported model to {fmt} format")
                    except Exception as e:
                        logger.warning(f"Failed to export to {fmt}: {e}")
            else:
                logger.warning("No trained weights found for export")
                
        except Exception as e:
            logger.error(f"Export failed: {e}")
            
    def validate_model(self, weights_path: Optional[str] = None):
        """Validate trained model"""
        if weights_path is None:
            weights_path = self.run_dir / 'weights' / 'best.pt'
            
        if not Path(weights_path).exists():
            logger.error(f"Weights file not found: {weights_path}")
            return False
            
        try:
            model = YOLO(str(weights_path))
            
            # Run validation
            val_args = {
                'data': self.config.get('data'),
                'imgsz': self.config.get('imgsz', 640),
                'batch': self.config.get('batch', 16),
                'device': self.config.get('device', 0),
                'project': str(self.run_dir),
                'name': 'validation'
            }
            
            logger.info("Running model validation...")
            results = model.val(**val_args)
            
            logger.info("Validation completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return False

def main():
    """Main training script"""
    parser = argparse.ArgumentParser(description='CityFlux YOLO Training Script')
    parser.add_argument('--config', '-c', required=True, help='Path to training configuration YAML')
    parser.add_argument('--name', '-n', help='Experiment name')
    parser.add_argument('--validate-only', '-v', action='store_true', help='Only run validation')
    parser.add_argument('--weights', '-w', help='Weights file for validation (if --validate-only)')
    
    args = parser.parse_args()
    
    # Initialize trainer
    trainer = CityFluxTrainer(args.config, args.name)
    
    if args.validate_only:
        success = trainer.validate_model(args.weights)
        sys.exit(0 if success else 1)
    else:
        success = trainer.train()
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()