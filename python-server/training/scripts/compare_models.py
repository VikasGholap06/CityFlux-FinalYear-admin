#!/usr/bin/env python3
"""
CityFlux Model Comparison and Benchmarking Script
Compare different YOLO variants and evaluate performance for vehicle detection
"""

import os
import sys
import yaml
import argparse
import time
import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
import logging
from datetime import datetime
import pandas as pd
import numpy as np

# Add project root to path
current_dir = Path(__file__).parent
project_root = current_dir.parent
sys.path.append(str(project_root))

try:
    from ultralytics import YOLO
    import torch
except ImportError:
    print("ERROR: ultralytics not installed. Please install with: pip install ultralytics")
    sys.exit(1)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelBenchmark:
    """Comprehensive model comparison and benchmarking"""
    
    def __init__(self, config_path: str):
        """Initialize benchmarking with configuration"""
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.results = {}
        
    def _load_config(self) -> Dict[str, Any]:
        """Load benchmarking configuration"""
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
            
    def benchmark_model(self, model_name: str, model_config: Dict[str, Any]) -> Dict[str, Any]:
        """Benchmark a single model variant"""
        logger.info(f"Benchmarking {model_name}...")
        
        try:
            # Initialize model
            model = YOLO(model_config['path'])
            
            # Get model info
            model_info = self._get_model_info(model, model_config)
            
            # Run performance benchmark
            perf_results = self._benchmark_performance(model)
            
            # Run accuracy evaluation if dataset available
            accuracy_results = self._evaluate_accuracy(model)
            
            # Combine results
            results = {
                'model_name': model_name,
                'model_info': model_info,
                'performance': perf_results,
                'accuracy': accuracy_results,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"Completed benchmarking {model_name}")
            return results
            
        except Exception as e:
            logger.error(f"Failed to benchmark {model_name}: {e}")
            return {
                'model_name': model_name,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
            
    def _get_model_info(self, model: YOLO, config: Dict[str, Any]) -> Dict[str, Any]:
        """Get model information and statistics"""
        info = {}
        
        try:
            # Model file size
            model_path = Path(config['path'])
            if model_path.exists():
                info['file_size_mb'] = model_path.stat().st_size / (1024 * 1024)
            
            # Parameter count
            if hasattr(model.model, 'model'):
                total_params = sum(p.numel() for p in model.model.parameters())
                trainable_params = sum(p.numel() for p in model.model.parameters() if p.requires_grad)
                info['total_parameters'] = total_params
                info['trainable_parameters'] = trainable_params
                info['parameters_mb'] = total_params * 4 / (1024 * 1024)  # Assuming float32
                
            # Model architecture info
            info['description'] = config.get('description', '')
            info['target_inference_time'] = config.get('target_inference_time', 0)
            info['target_model_size'] = config.get('target_model_size', 0)
            
        except Exception as e:
            logger.warning(f"Failed to get model info: {e}")
            
        return info
        
    def _benchmark_performance(self, model: YOLO) -> Dict[str, Any]:
        """Benchmark inference performance"""
        benchmark_config = self.config.get('benchmark', {})
        iterations = benchmark_config.get('iterations', 100)
        warmup_iterations = benchmark_config.get('warmup_iterations', 10)
        input_size = benchmark_config.get('input_size', [640, 640])
        
        # Create dummy input
        device = next(model.model.parameters()).device
        dummy_input = torch.randn(1, 3, input_size[0], input_size[1]).to(device)
        
        results = {}
        
        try:
            # Warmup
            logger.info(f"Warming up for {warmup_iterations} iterations...")
            with torch.no_grad():
                for _ in range(warmup_iterations):
                    _ = model.model(dummy_input)
                    
            # Synchronize GPU
            if device.type == 'cuda':
                torch.cuda.synchronize()
                
            # Benchmark inference time
            logger.info(f"Running benchmark for {iterations} iterations...")
            inference_times = []
            
            with torch.no_grad():
                for i in range(iterations):
                    start_time = time.perf_counter()
                    _ = model.model(dummy_input)
                    
                    if device.type == 'cuda':
                        torch.cuda.synchronize()
                        
                    end_time = time.perf_counter()
                    inference_times.append((end_time - start_time) * 1000)  # Convert to milliseconds
                    
            # Calculate statistics
            results['avg_inference_time_ms'] = np.mean(inference_times)
            results['std_inference_time_ms'] = np.std(inference_times)
            results['min_inference_time_ms'] = np.min(inference_times)
            results['max_inference_time_ms'] = np.max(inference_times)
            results['fps'] = 1000 / results['avg_inference_time_ms']
            results['iterations'] = iterations
            
            # GPU memory usage
            if device.type == 'cuda':
                results['gpu_memory_mb'] = torch.cuda.max_memory_allocated() / (1024 * 1024)
                torch.cuda.reset_max_memory_allocated()
                
            logger.info(f"Average inference time: {results['avg_inference_time_ms']:.2f}ms")
            logger.info(f"FPS: {results['fps']:.1f}")
            
        except Exception as e:
            logger.error(f"Performance benchmarking failed: {e}")
            results['error'] = str(e)
            
        return results
        
    def _evaluate_accuracy(self, model: YOLO) -> Dict[str, Any]:
        """Evaluate model accuracy on validation dataset"""
        eval_config = self.config.get('evaluation', {})
        
        if 'dataset' not in eval_config:
            logger.warning("No dataset specified for accuracy evaluation")
            return {}
            
        try:
            logger.info("Running accuracy evaluation...")
            
            # Run validation
            val_results = model.val(
                data=eval_config['dataset'],
                imgsz=eval_config.get('imgsz', 640),
                batch=eval_config.get('batch', 16),
                device=eval_config.get('device', 0),
                conf=eval_config.get('conf', 0.25),
                iou=eval_config.get('iou', 0.6),
                verbose=False
            )
            
            # Extract metrics
            results = {}
            if hasattr(val_results, 'box'):
                box_metrics = val_results.box
                results['map50'] = float(box_metrics.map50)
                results['map50_95'] = float(box_metrics.map)
                results['precision'] = float(box_metrics.mp)
                results['recall'] = float(box_metrics.mr)
                
                # Per-class metrics if available
                if hasattr(box_metrics, 'ap50') and box_metrics.ap50 is not None:
                    results['per_class_ap50'] = box_metrics.ap50.tolist()
                if hasattr(box_metrics, 'ap') and box_metrics.ap is not None:
                    results['per_class_ap'] = box_metrics.ap.tolist()
                    
            logger.info(f"mAP@0.5: {results.get('map50', 0):.3f}")
            logger.info(f"mAP@0.5:0.95: {results.get('map50_95', 0):.3f}")
            
            return results
            
        except Exception as e:
            logger.error(f"Accuracy evaluation failed: {e}")
            return {'error': str(e)}
            
    def compare_all_models(self) -> Dict[str, Any]:
        """Compare all models defined in configuration"""
        models_config = self.config.get('models', {})
        
        if not models_config:
            logger.error("No models defined in configuration")
            return {}
            
        logger.info(f"Comparing {len(models_config)} models...")
        
        all_results = {}
        
        for model_name, model_config in models_config.items():
            logger.info(f"\\nProcessing {model_name}...")
            results = self.benchmark_model(model_name, model_config)
            all_results[model_name] = results
            
        # Generate comparison summary
        summary = self._generate_comparison_summary(all_results)
        
        return {
            'individual_results': all_results,
            'comparison_summary': summary,
            'config': self.config,
            'timestamp': datetime.now().isoformat()
        }
        
    def _generate_comparison_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comparison summary and recommendations"""
        summary = {
            'metrics_comparison': {},
            'recommendations': {},
            'best_models': {}
        }
        
        # Extract metrics for comparison
        metrics_data = []
        
        for model_name, result in results.items():
            if 'error' in result:
                continue
                
            row = {'model': model_name}
            
            # Model info
            if 'model_info' in result:
                info = result['model_info']
                row.update({
                    'file_size_mb': info.get('file_size_mb', 0),
                    'parameters_m': info.get('total_parameters', 0) / 1e6,
                    'target_inference_ms': info.get('target_inference_time', 0)
                })
                
            # Performance metrics
            if 'performance' in result:
                perf = result['performance']
                row.update({
                    'avg_inference_ms': perf.get('avg_inference_time_ms', 0),
                    'fps': perf.get('fps', 0),
                    'gpu_memory_mb': perf.get('gpu_memory_mb', 0)
                })
                
            # Accuracy metrics
            if 'accuracy' in result:
                acc = result['accuracy']
                row.update({
                    'map50': acc.get('map50', 0),
                    'map50_95': acc.get('map50_95', 0),
                    'precision': acc.get('precision', 0),
                    'recall': acc.get('recall', 0)
                })
                
            metrics_data.append(row)
            
        if metrics_data:
            df = pd.DataFrame(metrics_data)
            summary['metrics_comparison'] = df.to_dict('records')
            
            # Find best models for different criteria
            if len(df) > 0:
                summary['best_models'] = {
                    'fastest_inference': df.loc[df['avg_inference_ms'].idxmin(), 'model'] if 'avg_inference_ms' in df.columns else None,
                    'highest_map50': df.loc[df['map50'].idxmax(), 'model'] if 'map50' in df.columns else None,
                    'smallest_size': df.loc[df['file_size_mb'].idxmin(), 'model'] if 'file_size_mb' in df.columns else None,
                    'best_fps': df.loc[df['fps'].idxmax(), 'model'] if 'fps' in df.columns else None
                }
                
        # Generate recommendations based on deployment targets
        deployment_targets = self.config.get('deployment_targets', {})
        recommendations = {}
        
        for target_name, target_config in deployment_targets.items():
            suitable_models = []
            
            for row in metrics_data:
                meets_criteria = True
                
                # Check inference time constraint
                if 'max_inference_time' in target_config:
                    if row.get('avg_inference_ms', float('inf')) > target_config['max_inference_time']:
                        meets_criteria = False
                        
                # Check accuracy constraint
                if 'min_map50' in target_config:
                    if row.get('map50', 0) < target_config['min_map50']:
                        meets_criteria = False
                        
                # Check FPS constraint
                if 'min_fps' in target_config:
                    if row.get('fps', 0) < target_config['min_fps']:
                        meets_criteria = False
                        
                if meets_criteria:
                    suitable_models.append({
                        'model': row['model'],
                        'score': row.get('map50', 0) * row.get('fps', 0) / max(row.get('avg_inference_ms', 1), 1)
                    })
                    
            # Sort by score and recommend top models
            suitable_models.sort(key=lambda x: x['score'], reverse=True)
            recommendations[target_name] = {
                'suitable_models': [m['model'] for m in suitable_models[:3]],
                'recommended': suitable_models[0]['model'] if suitable_models else None
            }
            
        summary['recommendations'] = recommendations
        
        return summary
        
    def save_results(self, results: Dict[str, Any], output_path: str):
        """Save comparison results to file"""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save JSON results
        json_path = output_path.with_suffix('.json')
        with open(json_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        logger.info(f"Results saved to {json_path}")
        
        # Save CSV summary if available
        if 'comparison_summary' in results and 'metrics_comparison' in results['comparison_summary']:
            csv_path = output_path.with_suffix('.csv')
            df = pd.DataFrame(results['comparison_summary']['metrics_comparison'])
            df.to_csv(csv_path, index=False)
            logger.info(f"Summary CSV saved to {csv_path}")
            
        # Save recommendations
        rec_path = output_path.parent / f"{output_path.stem}_recommendations.txt"
        with open(rec_path, 'w') as f:
            f.write("CityFlux Model Comparison Recommendations\\n")
            f.write("=" * 50 + "\\n\\n")
            
            if 'comparison_summary' in results:
                summary = results['comparison_summary']
                
                if 'best_models' in summary:
                    f.write("Best Models by Criteria:\\n")
                    f.write("-" * 25 + "\\n")
                    for criteria, model in summary['best_models'].items():
                        if model:
                            f.write(f"{criteria.replace('_', ' ').title()}: {model}\\n")
                    f.write("\\n")
                    
                if 'recommendations' in summary:
                    f.write("Deployment Recommendations:\\n")
                    f.write("-" * 28 + "\\n")
                    for target, rec in summary['recommendations'].items():
                        f.write(f"{target.replace('_', ' ').title()}:\\n")
                        if rec['recommended']:
                            f.write(f"  Recommended: {rec['recommended']}\\n")
                        if rec['suitable_models']:
                            f.write(f"  Alternatives: {', '.join(rec['suitable_models'])}\\n")
                        f.write("\\n")
                        
        logger.info(f"Recommendations saved to {rec_path}")

def main():
    """Main benchmarking script"""
    parser = argparse.ArgumentParser(description='CityFlux Model Comparison Script')
    parser.add_argument('--config', '-c', required=True, help='Path to comparison configuration YAML')
    parser.add_argument('--output', '-o', default='model_comparison_results', help='Output path prefix')
    parser.add_argument('--model', '-m', help='Benchmark specific model only')
    
    args = parser.parse_args()
    
    # Initialize benchmark
    benchmark = ModelBenchmark(args.config)
    
    if args.model:
        # Benchmark single model
        models_config = benchmark.config.get('models', {})
        if args.model not in models_config:
            logger.error(f"Model {args.model} not found in configuration")
            sys.exit(1)
            
        results = benchmark.benchmark_model(args.model, models_config[args.model])
        output_results = {
            'individual_results': {args.model: results},
            'timestamp': datetime.now().isoformat()
        }
    else:
        # Compare all models
        output_results = benchmark.compare_all_models()
        
    # Save results
    benchmark.save_results(output_results, args.output)
    
    logger.info("Benchmarking completed successfully!")

if __name__ == "__main__":
    main()