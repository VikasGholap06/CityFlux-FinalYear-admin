#!/usr/bin/env python3
"""
CityFlux Model Training and Fine-tuning Workflow
Production-ready model training for enhanced vehicle detection
"""

import os
import sys
import yaml
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging
from datetime import datetime
import subprocess
import time

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelTrainingWorkflow:
    """Complete model training and fine-tuning workflow"""
    
    def __init__(self, config_path: str):
        """Initialize training workflow"""
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.training_dir = Path(__file__).parent.parent
        self.scripts_dir = self.training_dir / "scripts"
        
        # Training state
        self.training_results = {
            'started': datetime.now().isoformat(),
            'models_trained': [],
            'best_model': None,
            'training_errors': [],
            'completed': False
        }
        
    def _load_config(self) -> Dict[str, Any]:
        """Load training workflow configuration"""
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
            
    def run_complete_workflow(self) -> bool:
        """Execute complete training workflow"""
        logger.info("🚀 Starting CityFlux model training workflow...")
        
        try:
            # Step 1: Validate dataset
            if not self._validate_dataset():
                logger.error("❌ Dataset validation failed")
                return False
                
            # Step 2: Run data augmentation if needed
            if self.config.get('run_augmentation', False):
                if not self._run_augmentation():
                    logger.error("❌ Data augmentation failed")
                    return False
                    
            # Step 3: Train multiple model variants
            if not self._train_all_models():
                logger.error("❌ Model training failed")
                return False
                
            # Step 4: Compare and select best model
            if not self._compare_models():
                logger.error("❌ Model comparison failed")
                return False
                
            # Step 5: Final validation
            if not self._final_validation():
                logger.error("❌ Final validation failed")
                return False
                
            self.training_results['completed'] = True
            self.training_results['completed_at'] = datetime.now().isoformat()
            
            logger.info("✅ Training workflow completed successfully!")
            self._save_results()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Training workflow failed: {e}")
            self.training_results['training_errors'].append(str(e))
            self._save_results()
            return False
            
    def _validate_dataset(self) -> bool:
        """Validate dataset before training"""
        logger.info("📊 Validating dataset...")
        
        dataset_path = self.config.get('dataset_path')
        if not dataset_path:
            logger.error("Dataset path not specified in config")
            return False
            
        # Run dataset validation script
        try:
            cmd = [
                sys.executable,
                str(self.scripts_dir / 'validate_dataset.py'),
                str(dataset_path),
                '--output', str(self.training_dir / 'logs' / 'dataset_validation')
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("✅ Dataset validation completed successfully")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Dataset validation failed: {e.stderr}")
            return False
            
    def _run_augmentation(self) -> bool:
        """Run data augmentation if configured"""
        logger.info("🔄 Running data augmentation...")
        
        aug_config = self.config.get('augmentation', {})
        
        try:
            cmd = [
                sys.executable,
                str(self.scripts_dir / 'augment_data.py'),
                '--input-images', str(aug_config['input_images']),
                '--input-labels', str(aug_config['input_labels']),
                '--output-images', str(aug_config['output_images']),
                '--output-labels', str(aug_config['output_labels']),
                '--workers', str(aug_config.get('workers', 4))
            ]
            
            if 'config_file' in aug_config:
                cmd.extend(['--config', str(aug_config['config_file'])])
                
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("✅ Data augmentation completed successfully")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Data augmentation failed: {e.stderr}")
            return False
            
    def _train_all_models(self) -> bool:
        """Train all configured model variants"""
        logger.info("🏋️ Training model variants...")
        
        models_config = self.config.get('models_to_train', [])
        if not models_config:
            logger.error("No models configured for training")
            return False
            
        success_count = 0
        
        for model_config in models_config:
            model_name = model_config['name']
            logger.info(f"Training {model_name}...")
            
            if self._train_single_model(model_config):
                self.training_results['models_trained'].append({
                    'name': model_name,
                    'config': model_config,
                    'status': 'completed',
                    'completed_at': datetime.now().isoformat()
                })
                success_count += 1
                logger.info(f"✅ {model_name} training completed")
            else:
                self.training_results['models_trained'].append({
                    'name': model_name,
                    'config': model_config,
                    'status': 'failed',
                    'failed_at': datetime.now().isoformat()
                })
                logger.error(f"❌ {model_name} training failed")
                
        if success_count == 0:
            logger.error("No models trained successfully")
            return False
            
        logger.info(f"✅ Successfully trained {success_count}/{len(models_config)} models")
        return True
        
    def _train_single_model(self, model_config: Dict[str, Any]) -> bool:
        """Train a single model variant"""
        try:
            cmd = [
                sys.executable,
                str(self.scripts_dir / 'train.py'),
                '--config', str(model_config['config_file']),
                '--name', model_config['name']
            ]
            
            # Run training with timeout
            timeout = model_config.get('timeout_minutes', 120) * 60  # Convert to seconds
            
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=timeout,
                check=True
            )
            
            return True
            
        except subprocess.TimeoutExpired:
            logger.error(f"Training timeout for {model_config['name']}")
            return False
        except subprocess.CalledProcessError as e:
            logger.error(f"Training failed for {model_config['name']}: {e.stderr}")
            return False
            
    def _compare_models(self) -> bool:
        """Compare trained models and select best one"""
        logger.info("📊 Comparing trained models...")
        
        comparison_config = self.config.get('model_comparison', {})
        if not comparison_config:
            logger.warning("No model comparison config found, skipping comparison")
            return True
            
        try:
            cmd = [
                sys.executable,
                str(self.scripts_dir / 'compare_models.py'),
                '--config', str(comparison_config['config_file']),
                '--output', str(self.training_dir / 'logs' / 'model_comparison')
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            # Try to parse comparison results to find best model
            self._extract_best_model()
            
            logger.info("✅ Model comparison completed")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Model comparison failed: {e.stderr}")
            return False
            
    def _extract_best_model(self):
        """Extract best model from comparison results"""
        try:
            comparison_file = self.training_dir / 'logs' / 'model_comparison.json'
            if comparison_file.exists():
                with open(comparison_file, 'r') as f:
                    results = json.load(f)
                    
                # Extract best model based on criteria
                if 'comparison_summary' in results and 'best_models' in results['comparison_summary']:
                    best_models = results['comparison_summary']['best_models']
                    
                    # Prioritize highest mAP model for accuracy
                    self.training_results['best_model'] = {
                        'highest_accuracy': best_models.get('highest_map50'),
                        'fastest_inference': best_models.get('fastest_inference'),
                        'smallest_size': best_models.get('smallest_size'),
                        'recommendation': best_models.get('highest_map50')  # Default recommendation
                    }
                    
        except Exception as e:
            logger.warning(f"Could not extract best model info: {e}")
            
    def _final_validation(self) -> bool:
        """Run final validation on best model"""
        logger.info("🔍 Running final validation...")
        
        best_model = self.training_results.get('best_model', {}).get('recommendation')
        if not best_model:
            logger.warning("No best model identified, skipping final validation")
            return True
            
        # Find model weights path
        model_weights = self._find_model_weights(best_model)
        if not model_weights:
            logger.warning(f"Could not find weights for {best_model}")
            return True
            
        try:
            validation_config = self.config.get('validation', {})
            cmd = [
                sys.executable,
                str(self.scripts_dir / 'train.py'),
                '--config', str(validation_config.get('config_file', 'configs/validation.yaml')),
                '--validate-only',
                '--weights', str(model_weights)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("✅ Final validation completed")
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Final validation failed: {e.stderr}")
            return False
            
    def _find_model_weights(self, model_name: str) -> Optional[Path]:
        """Find model weights file for given model name"""
        # Look in logs/experiments directory
        experiments_dir = self.training_dir / 'logs' / 'experiments'
        if not experiments_dir.exists():
            return None
            
        # Look for model directory
        model_dir = experiments_dir / model_name
        if not model_dir.exists():
            return None
            
        # Look for best.pt weights
        weights_file = model_dir / 'weights' / 'best.pt'
        if weights_file.exists():
            return weights_file
            
        # Fallback to last.pt
        weights_file = model_dir / 'weights' / 'last.pt'
        if weights_file.exists():
            return weights_file
            
        return None
        
    def _save_results(self):
        """Save training results to file"""
        results_file = self.training_dir / 'logs' / 'training_workflow_results.json'
        results_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(results_file, 'w') as f:
            json.dump(self.training_results, f, indent=2)
            
        logger.info(f"Training results saved to {results_file}")
        
    def create_workflow_config_template(self, output_path: str):
        """Create workflow configuration template"""
        template = {
            'workflow_name': 'CityFlux Vehicle Detection Model Training',
            'dataset_path': '../dataset',  # Path to dataset directory
            
            # Data augmentation (optional)
            'run_augmentation': True,
            'augmentation': {
                'input_images': '../dataset/images/train',
                'input_labels': '../dataset/labels/train',
                'output_images': '../dataset/images/train_augmented',
                'output_labels': '../dataset/labels/train_augmented',
                'config_file': 'configs/augmentation_config.yaml',
                'workers': 4
            },
            
            # Models to train
            'models_to_train': [
                {
                    'name': 'yolov8n_cityflux_realtime',
                    'config_file': 'configs/train_traffic.yaml',
                    'timeout_minutes': 60,
                    'description': 'Fast real-time model for traffic monitoring'
                },
                {
                    'name': 'yolov8s_cityflux_balanced',
                    'config_file': 'configs/train_parking.yaml',
                    'timeout_minutes': 90,
                    'description': 'Balanced model for parking scenarios'
                },
                {
                    'name': 'yolov8m_cityflux_accurate',
                    'config_file': 'configs/train_finetune.yaml',
                    'timeout_minutes': 120,
                    'description': 'High accuracy model for critical applications'
                }
            ],
            
            # Model comparison
            'model_comparison': {
                'config_file': 'configs/model_comparison.yaml',
                'enabled': True
            },
            
            # Final validation
            'validation': {
                'config_file': 'configs/validation.yaml',
                'enabled': True
            },
            
            # Quality gates
            'quality_gates': {
                'minimum_map50': 0.75,
                'minimum_models_successful': 1,
                'maximum_inference_time_ms': 50
            }
        }
        
        with open(output_path, 'w') as f:
            yaml.dump(template, f, indent=2)
            
        logger.info(f"Workflow config template saved to {output_path}")

def main():
    """Main training workflow script"""
    import argparse
    
    parser = argparse.ArgumentParser(description='CityFlux Model Training Workflow')
    parser.add_argument('--config', '-c', help='Workflow configuration file')
    parser.add_argument('--create-template', '-t', help='Create workflow template at specified path')
    parser.add_argument('--dry-run', action='store_true', help='Validate configuration without running training')
    
    args = parser.parse_args()
    
    if args.create_template:
        workflow = ModelTrainingWorkflow.__new__(ModelTrainingWorkflow)  # Create without __init__
        workflow.create_workflow_config_template(args.create_template)
        return
        
    if not args.config:
        logger.error("Workflow configuration file required. Use --config or --create-template")
        sys.exit(1)
        
    # Initialize and run workflow
    workflow = ModelTrainingWorkflow(args.config)
    
    if args.dry_run:
        logger.info("Dry run - configuration validated successfully")
        return
        
    success = workflow.run_complete_workflow()
    
    # Print final summary
    print(f"\n{'='*60}")
    print("TRAINING WORKFLOW SUMMARY")
    print(f"{'='*60}")
    
    if success:
        print("✅ Training workflow completed successfully!")
        
        results = workflow.training_results
        print(f"Models trained: {len([m for m in results['models_trained'] if m['status'] == 'completed'])}")
        
        if results.get('best_model', {}).get('recommendation'):
            print(f"Best model: {results['best_model']['recommendation']}")
            
        print(f"\nResults saved to: {workflow.training_dir}/logs/training_workflow_results.json")
        
    else:
        print("❌ Training workflow failed!")
        print("Check logs for detailed error information")
        
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()