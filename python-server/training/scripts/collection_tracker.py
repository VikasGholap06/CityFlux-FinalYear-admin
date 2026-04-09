#!/usr/bin/env python3
"""
CityFlux Data Collection Progress Tracker and Annotation Helper
Tools for tracking collection progress and assisting with annotation workflow
"""

import os
import cv2
import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
import logging
from datetime import datetime
import pandas as pd
from collections import defaultdict, Counter
import matplotlib.pyplot as plt

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CollectionTracker:
    """Track data collection progress and generate reports"""
    
    def __init__(self, project_dir: str):
        """Initialize tracker with project directory"""
        self.project_dir = Path(project_dir)
        self.progress_file = self.project_dir / 'collection_progress.json'
        self.targets = self._load_targets()
        self.progress_data = self._load_progress()
        
    def _load_targets(self) -> Dict[str, Any]:
        """Load collection targets"""
        return {
            'total_images': 5000,
            'scenarios': {
                'parking_indoor': 1250,
                'parking_outdoor': 1250, 
                'traffic_urban': 1250,
                'traffic_highway': 1250
            },
            'classes': {
                'car': 0.40,      # 40% of annotations
                'bike': 0.35,     # 35% of annotations  
                'truck': 0.15,    # 15% of annotations
                'bus': 0.10       # 10% of annotations
            },
            'conditions': {
                'day': 0.60,      # 60% day images
                'twilight': 0.25, # 25% twilight images
                'night': 0.15     # 15% night images
            },
            'weather': {
                'clear': 0.70,    # 70% clear weather
                'overcast': 0.20, # 20% overcast
                'rain': 0.10      # 10% rain/adverse weather
            }
        }
        
    def _load_progress(self) -> Dict[str, Any]:
        """Load existing progress data"""
        if self.progress_file.exists():
            with open(self.progress_file, 'r') as f:
                return json.load(f)
        return {
            'sessions': [],
            'statistics': {
                'total_collected': 0,
                'scenario_counts': defaultdict(int),
                'condition_counts': defaultdict(int),
                'weather_counts': defaultdict(int)
            },
            'last_updated': datetime.now().isoformat()
        }
        
    def add_collection_session(self, 
                             session_data: Dict[str, Any]) -> None:
        """Add new collection session data"""
        
        # Validate session data
        required_fields = ['date', 'location', 'scenario', 'condition', 'weather', 'image_count']
        for field in required_fields:
            if field not in session_data:
                raise ValueError(f"Missing required field: {field}")
                
        # Add timestamp
        session_data['timestamp'] = datetime.now().isoformat()
        
        # Add to sessions
        self.progress_data['sessions'].append(session_data)
        
        # Update statistics
        self.progress_data['statistics']['total_collected'] += session_data['image_count']
        self.progress_data['statistics']['scenario_counts'][session_data['scenario']] += session_data['image_count']
        self.progress_data['statistics']['condition_counts'][session_data['condition']] += session_data['image_count']
        self.progress_data['statistics']['weather_counts'][session_data['weather']] += session_data['image_count']
        
        self.progress_data['last_updated'] = datetime.now().isoformat()
        
        # Save progress
        self._save_progress()
        
        logger.info(f"Added collection session: {session_data['image_count']} images from {session_data['location']}")
        
    def _save_progress(self):
        """Save progress data to file"""
        self.progress_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.progress_file, 'w') as f:
            json.dump(self.progress_data, f, indent=2)
            
    def generate_progress_report(self) -> Dict[str, Any]:
        """Generate comprehensive progress report"""
        stats = self.progress_data['statistics']
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'overall_progress': {
                'collected': stats['total_collected'],
                'target': self.targets['total_images'],
                'percentage': (stats['total_collected'] / self.targets['total_images']) * 100
            },
            'scenario_progress': {},
            'condition_progress': {},
            'weather_progress': {},
            'recommendations': [],
            'next_priorities': []
        }
        
        # Scenario progress
        for scenario, target in self.targets['scenarios'].items():
            collected = stats['scenario_counts'].get(scenario, 0)
            report['scenario_progress'][scenario] = {
                'collected': collected,
                'target': target,
                'percentage': (collected / target) * 100 if target > 0 else 0
            }
            
        # Condition progress
        total_for_conditions = stats['total_collected']
        for condition, target_ratio in self.targets['conditions'].items():
            collected = stats['condition_counts'].get(condition, 0)
            target_count = self.targets['total_images'] * target_ratio
            report['condition_progress'][condition] = {
                'collected': collected,
                'target': int(target_count),
                'percentage': (collected / target_count) * 100 if target_count > 0 else 0
            }
            
        # Weather progress  
        for weather, target_ratio in self.targets['weather'].items():
            collected = stats['weather_counts'].get(weather, 0)
            target_count = self.targets['total_images'] * target_ratio
            report['weather_progress'][weather] = {
                'collected': collected,
                'target': int(target_count),
                'percentage': (collected / target_count) * 100 if target_count > 0 else 0
            }
            
        # Generate recommendations
        report['recommendations'] = self._generate_collection_recommendations(report)
        report['next_priorities'] = self._get_next_priorities(report)
        
        return report
        
    def _generate_collection_recommendations(self, report: Dict[str, Any]) -> List[str]:
        """Generate collection recommendations based on progress"""
        recommendations = []
        
        # Check overall progress
        overall_pct = report['overall_progress']['percentage']
        if overall_pct < 20:
            recommendations.append("Focus on establishing consistent collection routine - aim for 100+ images per session")
        elif overall_pct < 50:
            recommendations.append("Good progress! Continue with diverse location collection")
        elif overall_pct < 80:
            recommendations.append("Excellent progress! Focus on filling gaps in underrepresented categories")
        
        # Check scenario balance
        scenario_percentages = [data['percentage'] for data in report['scenario_progress'].values()]
        if max(scenario_percentages) - min(scenario_percentages) > 30:
            recommendations.append("Scenario collection is unbalanced - prioritize underrepresented scenarios")
            
        # Check condition balance
        condition_percentages = [data['percentage'] for data in report['condition_progress'].values()]
        if any(pct < 50 for pct in condition_percentages):
            underrepresented = [cond for cond, data in report['condition_progress'].items() if data['percentage'] < 50]
            recommendations.append(f"Need more images in conditions: {', '.join(underrepresented)}")
            
        # Check weather balance
        weather_percentages = [data['percentage'] for data in report['weather_progress'].values()]
        if report['weather_progress'].get('rain', {}).get('percentage', 0) < 30:
            recommendations.append("Prioritize collection during rainy/adverse weather conditions (safely)")
            
        return recommendations
        
    def _get_next_priorities(self, report: Dict[str, Any]) -> List[str]:
        """Get next collection priorities"""
        priorities = []
        
        # Find most underrepresented scenario
        min_scenario = min(report['scenario_progress'].items(), key=lambda x: x[1]['percentage'])
        if min_scenario[1]['percentage'] < 80:
            priorities.append(f"Priority scenario: {min_scenario[0]} ({min_scenario[1]['percentage']:.1f}% complete)")
            
        # Find most underrepresented condition
        min_condition = min(report['condition_progress'].items(), key=lambda x: x[1]['percentage'])
        if min_condition[1]['percentage'] < 80:
            priorities.append(f"Priority condition: {min_condition[0]} ({min_condition[1]['percentage']:.1f}% complete)")
            
        # Find most underrepresented weather
        min_weather = min(report['weather_progress'].items(), key=lambda x: x[1]['percentage'])
        if min_weather[1]['percentage'] < 80:
            priorities.append(f"Priority weather: {min_weather[0]} ({min_weather[1]['percentage']:.1f}% complete)")
            
        return priorities
        
    def save_report(self, output_path: str):
        """Save progress report to file"""
        report = self.generate_progress_report()
        
        # Save JSON report
        json_path = Path(output_path).with_suffix('.json')
        with open(json_path, 'w') as f:
            json.dump(report, f, indent=2)
            
        # Save human-readable report
        txt_path = Path(output_path).with_suffix('.txt')
        with open(txt_path, 'w') as f:
            f.write("CityFlux Data Collection Progress Report\\n")
            f.write("=" * 50 + "\\n\\n")
            
            # Overall progress
            overall = report['overall_progress']
            f.write(f"Overall Progress: {overall['collected']}/{overall['target']} ({overall['percentage']:.1f}%)\\n\\n")
            
            # Scenario progress
            f.write("Scenario Progress:\\n")
            f.write("-" * 20 + "\\n")
            for scenario, data in report['scenario_progress'].items():
                f.write(f"{scenario}: {data['collected']}/{data['target']} ({data['percentage']:.1f}%)\\n")
            f.write("\\n")
            
            # Condition progress
            f.write("Condition Progress:\\n")
            f.write("-" * 20 + "\\n")
            for condition, data in report['condition_progress'].items():
                f.write(f"{condition}: {data['collected']}/{data['target']} ({data['percentage']:.1f}%)\\n")
            f.write("\\n")
            
            # Recommendations
            f.write("Recommendations:\\n")
            f.write("-" * 15 + "\\n")
            for rec in report['recommendations']:
                f.write(f"• {rec}\\n")
            f.write("\\n")
            
            # Next priorities
            f.write("Next Priorities:\\n")
            f.write("-" * 15 + "\\n")
            for priority in report['next_priorities']:
                f.write(f"• {priority}\\n")
                
        logger.info(f"Progress report saved to {json_path} and {txt_path}")

class AnnotationHelper:
    """Helper tools for annotation workflow"""
    
    def __init__(self):
        """Initialize annotation helper"""
        self.class_names = {0: 'car', 1: 'bike', 2: 'truck', 3: 'bus'}
        self.class_colors = {
            0: (0, 255, 0),    # Green for cars
            1: (255, 0, 0),    # Blue for bikes
            2: (0, 0, 255),    # Red for trucks
            3: (255, 255, 0)   # Cyan for buses
        }
        
    def visualize_annotations(self, 
                            image_path: str, 
                            label_path: str, 
                            output_path: Optional[str] = None) -> np.ndarray:
        """Visualize YOLO annotations on image"""
        
        # Load image
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Cannot load image: {image_path}")
            
        h, w = image.shape[:2]
        
        # Load labels
        if Path(label_path).exists():
            with open(label_path, 'r') as f:
                lines = f.readlines()
                
            for line in lines:
                parts = line.strip().split()
                if len(parts) != 5:
                    continue
                    
                try:
                    class_id = int(parts[0])
                    x_center, y_center, width, height = map(float, parts[1:5])
                    
                    # Convert to pixel coordinates
                    x_center *= w
                    y_center *= h
                    width *= w
                    height *= h
                    
                    # Calculate bbox corners
                    x1 = int(x_center - width / 2)
                    y1 = int(y_center - height / 2)
                    x2 = int(x_center + width / 2)
                    y2 = int(y_center + height / 2)
                    
                    # Draw bounding box
                    color = self.class_colors.get(class_id, (128, 128, 128))
                    cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
                    
                    # Draw label
                    label_text = self.class_names.get(class_id, f'class_{class_id}')
                    label_size = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
                    
                    # Background for text
                    cv2.rectangle(image, (x1, y1 - label_size[1] - 5), 
                                (x1 + label_size[0], y1), color, -1)
                    
                    # Text
                    cv2.putText(image, label_text, (x1, y1 - 3), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                              
                except ValueError:
                    continue
                    
        # Save if output path provided
        if output_path:
            cv2.imwrite(output_path, image)
            
        return image
        
    def batch_visualize(self, 
                       images_dir: str, 
                       labels_dir: str, 
                       output_dir: str,
                       max_images: int = 50):
        """Batch visualize annotations for quality checking"""
        
        images_dir = Path(images_dir)
        labels_dir = Path(labels_dir)
        output_dir = Path(output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Find images
        image_files = list(images_dir.glob('*.jpg')) + list(images_dir.glob('*.png'))
        image_files = image_files[:max_images]  # Limit for performance
        
        logger.info(f"Visualizing annotations for {len(image_files)} images...")
        
        for img_path in image_files:
            label_path = labels_dir / f"{img_path.stem}.txt"
            output_path = output_dir / f"vis_{img_path.name}"
            
            try:
                self.visualize_annotations(str(img_path), str(label_path), str(output_path))
            except Exception as e:
                logger.warning(f"Failed to visualize {img_path}: {e}")
                
        logger.info(f"Visualization completed. Check {output_dir} for results.")
        
    def generate_annotation_stats(self, labels_dir: str) -> Dict[str, Any]:
        """Generate annotation statistics for quality assessment"""
        
        labels_dir = Path(labels_dir)
        
        stats = {
            'total_files': 0,
            'total_annotations': 0,
            'class_distribution': defaultdict(int),
            'bbox_size_stats': defaultdict(list),
            'files_by_annotation_count': defaultdict(int),
            'empty_files': 0
        }
        
        label_files = list(labels_dir.glob('*.txt'))
        
        for label_file in label_files:
            stats['total_files'] += 1
            file_annotations = 0
            
            try:
                with open(label_file, 'r') as f:
                    lines = f.readlines()
                    
                for line in lines:
                    parts = line.strip().split()
                    if len(parts) != 5:
                        continue
                        
                    class_id = int(parts[0])
                    width, height = float(parts[3]), float(parts[4])
                    
                    stats['total_annotations'] += 1
                    stats['class_distribution'][class_id] += 1
                    stats['bbox_size_stats'][class_id].append(width * height)
                    file_annotations += 1
                    
                if file_annotations == 0:
                    stats['empty_files'] += 1
                else:
                    stats['files_by_annotation_count'][file_annotations] += 1
                    
            except Exception as e:
                logger.warning(f"Error processing {label_file}: {e}")
                
        # Calculate averages
        stats['avg_annotations_per_file'] = stats['total_annotations'] / max(stats['total_files'], 1)
        
        # Calculate bbox size averages
        for class_id, sizes in stats['bbox_size_stats'].items():
            if sizes:
                stats['bbox_size_stats'][class_id] = {
                    'avg': np.mean(sizes),
                    'min': np.min(sizes),
                    'max': np.max(sizes),
                    'std': np.std(sizes)
                }
                
        return dict(stats)

def main():
    """Main function for collection tracking"""
    import argparse
    
    parser = argparse.ArgumentParser(description='CityFlux Collection Progress Tracker')
    parser.add_argument('command', choices=['track', 'report', 'visualize', 'stats'], 
                       help='Command to execute')
    parser.add_argument('--project-dir', '-p', default='.', help='Project directory')
    parser.add_argument('--output', '-o', help='Output path for reports')
    
    # For track command
    parser.add_argument('--location', help='Collection location')
    parser.add_argument('--scenario', choices=['parking_indoor', 'parking_outdoor', 'traffic_urban', 'traffic_highway'],
                       help='Collection scenario')
    parser.add_argument('--condition', choices=['day', 'twilight', 'night'], help='Lighting condition')
    parser.add_argument('--weather', choices=['clear', 'overcast', 'rain'], help='Weather condition')
    parser.add_argument('--count', type=int, help='Number of images collected')
    
    # For visualize command
    parser.add_argument('--images-dir', help='Images directory')
    parser.add_argument('--labels-dir', help='Labels directory')
    parser.add_argument('--max-images', type=int, default=50, help='Maximum images to visualize')
    
    args = parser.parse_args()
    
    if args.command == 'track':
        # Add collection session
        if not all([args.location, args.scenario, args.condition, args.weather, args.count]):
            parser.error("track command requires --location, --scenario, --condition, --weather, and --count")
            
        tracker = CollectionTracker(args.project_dir)
        session_data = {
            'date': datetime.now().strftime('%Y-%m-%d'),
            'location': args.location,
            'scenario': args.scenario,
            'condition': args.condition,
            'weather': args.weather,
            'image_count': args.count
        }
        
        tracker.add_collection_session(session_data)
        print(f"Added collection session: {args.count} images")
        
    elif args.command == 'report':
        # Generate progress report
        tracker = CollectionTracker(args.project_dir)
        output_path = args.output or 'collection_progress_report'
        tracker.save_report(output_path)
        print(f"Progress report saved to {output_path}")
        
    elif args.command == 'visualize':
        # Visualize annotations
        if not all([args.images_dir, args.labels_dir]):
            parser.error("visualize command requires --images-dir and --labels-dir")
            
        helper = AnnotationHelper()
        output_dir = args.output or 'annotation_visualizations'
        helper.batch_visualize(args.images_dir, args.labels_dir, output_dir, args.max_images)
        print(f"Visualizations saved to {output_dir}")
        
    elif args.command == 'stats':
        # Generate annotation statistics
        if not args.labels_dir:
            parser.error("stats command requires --labels-dir")
            
        helper = AnnotationHelper()
        stats = helper.generate_annotation_stats(args.labels_dir)
        
        output_path = args.output or 'annotation_stats.json'
        with open(output_path, 'w') as f:
            json.dump(stats, f, indent=2)
            
        print(f"Annotation statistics saved to {output_path}")
        print(f"Total annotations: {stats['total_annotations']}")
        print(f"Average per file: {stats['avg_annotations_per_file']:.1f}")

if __name__ == "__main__":
    main()