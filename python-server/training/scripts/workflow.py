#!/usr/bin/env python3
"""
CityFlux Training Workflow Manager
Orchestrates the complete training pipeline from data preparation to model evaluation
"""

import os
import sys
import yaml
import argparse
from pathlib import Path
import logging
import subprocess
from typing import Dict, List, Any, Optional
from datetime import datetime
import json

# Add project root to path
current_dir = Path(__file__).parent
project_root = current_dir.parent
sys.path.append(str(project_root))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TrainingWorkflow:
    """Complete training workflow manager"""
    
    def __init__(self, workflow_config_path: str):
        """Initialize workflow with configuration"""
        self.config_path = Path(workflow_config_path)
        self.config = self._load_config()
        
        # Setup paths
        self.scripts_dir = Path(__file__).parent
        self.project_dir = self.scripts_dir.parent
        
        # Workflow state
        self.workflow_state = {
            'started': datetime.now().isoformat(),
            'steps_completed': [],
            'current_step': None,
            'errors': []
        }
        
    def _load_config(self) -> Dict[str, Any]:
        """Load workflow configuration"""
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
            
    def run_workflow(self) -> bool:
        """Execute complete training workflow"""
        logger.info("Starting CityFlux training workflow...")
        
        workflow_steps = self.config.get('workflow_steps', [])
        
        for step_config in workflow_steps:
            step_name = step_config['name']
            self.workflow_state['current_step'] = step_name
            
            logger.info(f"Executing step: {step_name}")
            
            if not self._execute_step(step_config):
                logger.error(f"Step {step_name} failed. Stopping workflow.")
                return False
                
            self.workflow_state['steps_completed'].append(step_name)
            logger.info(f"Step {step_name} completed successfully")
            
        self.workflow_state['completed'] = datetime.now().isoformat()
        self.workflow_state['current_step'] = None
        
        logger.info("Training workflow completed successfully!")
        self._save_workflow_state()
        
        return True
        
    def _execute_step(self, step_config: Dict[str, Any]) -> bool:
        """Execute a single workflow step"""
        step_type = step_config.get('type')
        
        try:
            if step_type == 'data_augmentation':
                return self._run_data_augmentation(step_config)
            elif step_type == 'training':
                return self._run_training(step_config)
            elif step_type == 'validation':
                return self._run_validation(step_config)
            elif step_type == 'model_comparison':
                return self._run_model_comparison(step_config)
            elif step_type == 'export':
                return self._run_export(step_config)
            else:
                logger.error(f"Unknown step type: {step_type}")
                return False
                
        except Exception as e:
            error_msg = f"Step {step_config['name']} failed with error: {e}"
            logger.error(error_msg)
            self.workflow_state['errors'].append(error_msg)
            return False
            
    def _run_data_augmentation(self, step_config: Dict[str, Any]) -> bool:
        """Run data augmentation step"""
        aug_config = step_config.get('config', {})
        
        cmd = [
            sys.executable,
            str(self.scripts_dir / 'augment_data.py'),
            '--input-images', str(aug_config['input_images_dir']),
            '--input-labels', str(aug_config['input_labels_dir']),
            '--output-images', str(aug_config['output_images_dir']),
            '--output-labels', str(aug_config['output_labels_dir']),
            '--workers', str(aug_config.get('workers', 4))
        ]
        
        if 'config_file' in aug_config:
            cmd.extend(['--config', str(aug_config['config_file'])])
            
        return self._run_subprocess(cmd, "Data Augmentation")
        
    def _run_training(self, step_config: Dict[str, Any]) -> bool:
        """Run model training step"""
        train_config = step_config.get('config', {})
        
        cmd = [
            sys.executable,
            str(self.scripts_dir / 'train.py'),
            '--config', str(train_config['config_file'])
        ]
        
        if 'name' in train_config:
            cmd.extend(['--name', train_config['name']])
            
        return self._run_subprocess(cmd, "Model Training")
        
    def _run_validation(self, step_config: Dict[str, Any]) -> bool:
        """Run model validation step"""
        val_config = step_config.get('config', {})
        
        cmd = [
            sys.executable,
            str(self.scripts_dir / 'train.py'),
            '--config', str(val_config['config_file']),
            '--validate-only'
        ]
        
        if 'weights' in val_config:
            cmd.extend(['--weights', str(val_config['weights'])])
            
        return self._run_subprocess(cmd, "Model Validation")
        
    def _run_model_comparison(self, step_config: Dict[str, Any]) -> bool:
        """Run model comparison step"""
        comp_config = step_config.get('config', {})
        
        cmd = [
            sys.executable,
            str(self.scripts_dir / 'compare_models.py'),
            '--config', str(comp_config['config_file']),
            '--output', str(comp_config.get('output_prefix', 'model_comparison'))
        ]
        
        return self._run_subprocess(cmd, "Model Comparison")
        
    def _run_export(self, step_config: Dict[str, Any]) -> bool:
        """Run model export step"""
        # This would be implemented based on specific export requirements
        logger.info("Export step - placeholder implementation")
        return True
        
    def _run_subprocess(self, cmd: List[str], step_name: str) -> bool:
        """Run subprocess and handle output"""
        logger.info(f"Running command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            
            logger.info(f"{step_name} completed successfully")
            
            # Log output if verbose
            if self.config.get('verbose_output', False):
                if result.stdout:
                    logger.info(f"{step_name} stdout:\\n{result.stdout}")
                if result.stderr:
                    logger.warning(f"{step_name} stderr:\\n{result.stderr}")
                    
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"{step_name} failed with return code {e.returncode}")
            if e.stdout:
                logger.error(f"stdout: {e.stdout}")
            if e.stderr:
                logger.error(f"stderr: {e.stderr}")
            return False
            
    def _save_workflow_state(self):
        """Save workflow state to file"""
        state_file = self.project_dir / 'logs' / 'workflow_state.json'
        state_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(state_file, 'w') as f:
            json.dump(self.workflow_state, f, indent=2)
            
        logger.info(f"Workflow state saved to {state_file}")
        
    def create_workflow_template(self, output_path: str):
        """Create workflow configuration template"""
        template = {
            'workflow_name': 'CityFlux Vehicle Detection Training',
            'description': 'Complete training pipeline for vehicle counting',
            'verbose_output': True,
            
            'workflow_steps': [
                {
                    'name': 'augment_training_data',
                    'type': 'data_augmentation',
                    'description': 'Augment training dataset for robustness',
                    'config': {
                        'input_images_dir': '../dataset/images/train',
                        'input_labels_dir': '../dataset/labels/train',
                        'output_images_dir': '../dataset/images/train_augmented',
                        'output_labels_dir': '../dataset/labels/train_augmented',
                        'config_file': '../configs/augmentation_config.yaml',
                        'workers': 4
                    }
                },
                {
                    'name': 'train_nano_model',
                    'type': 'training',
                    'description': 'Train YOLOv8n for real-time performance',
                    'config': {
                        'config_file': '../configs/train_traffic.yaml',
                        'name': 'yolov8n_cityflux_traffic'
                    }
                },
                {
                    'name': 'train_small_model',
                    'type': 'training', 
                    'description': 'Train YOLOv8s for balanced performance',
                    'config': {
                        'config_file': '../configs/train_parking.yaml',
                        'name': 'yolov8s_cityflux_parking'
                    }
                },
                {
                    'name': 'finetune_medium_model',
                    'type': 'training',
                    'description': 'Fine-tune YOLOv8m for high accuracy',
                    'config': {
                        'config_file': '../configs/train_finetune.yaml',
                        'name': 'yolov8m_cityflux_finetune'
                    }
                },
                {
                    'name': 'compare_all_models',
                    'type': 'model_comparison',
                    'description': 'Compare performance of all trained models',
                    'config': {
                        'config_file': '../configs/model_comparison.yaml',
                        'output_prefix': '../logs/final_model_comparison'
                    }
                },
                {
                    'name': 'validate_best_models',
                    'type': 'validation',
                    'description': 'Final validation of best performing models',
                    'config': {
                        'config_file': '../configs/validation.yaml'
                    }
                }
            ]
        }
        
        with open(output_path, 'w') as f:
            yaml.dump(template, f, indent=2)
            
        logger.info(f"Workflow template saved to {output_path}")

def main():
    """Main workflow script"""
    parser = argparse.ArgumentParser(description='CityFlux Training Workflow Manager')
    parser.add_argument('--config', '-c', help='Workflow configuration YAML file')
    parser.add_argument('--create-template', '-t', help='Create workflow template at specified path')
    parser.add_argument('--resume', '-r', action='store_true', help='Resume from last checkpoint')
    
    args = parser.parse_args()
    
    if args.create_template:
        workflow = TrainingWorkflow.__new__(TrainingWorkflow)  # Create without __init__
        workflow.create_workflow_template(args.create_template)
        return
        
    if not args.config:
        logger.error("Workflow configuration file is required. Use --config or --create-template")
        sys.exit(1)
        
    # Initialize and run workflow
    workflow = TrainingWorkflow(args.config)
    
    success = workflow.run_workflow()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()