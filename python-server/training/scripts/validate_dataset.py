#!/usr/bin/env python3
"""
CityFlux Dataset Quality Control and Validation Tools
Automated tools for validating dataset quality and annotation accuracy
"""

import os
import cv2
import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Any
import logging
from datetime import datetime
import pandas as pd
from collections import defaultdict, Counter

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatasetValidator:
    """Comprehensive dataset validation and quality control"""
    
    def __init__(self, dataset_path: str):
        """Initialize validator with dataset path"""
        self.dataset_path = Path(dataset_path)
        self.issues = []
        self.stats = defaultdict(int)
        self.class_names = {0: 'car', 1: 'bike', 2: 'truck', 3: 'bus'}
        
    def validate_dataset(self) -> Dict[str, Any]:
        """Run complete dataset validation"""
        logger.info("Starting dataset validation...")
        
        results = {
            'timestamp': datetime.now().isoformat(),
            'dataset_path': str(self.dataset_path),
            'validation_results': {},
            'statistics': {},
            'issues': [],
            'recommendations': []
        }
        
        # Check directory structure
        structure_valid = self._validate_structure()
        results['validation_results']['structure'] = structure_valid
        
        # Validate images and labels
        if structure_valid:
            image_stats = self._validate_images()
            label_stats = self._validate_labels()
            
            results['validation_results']['images'] = image_stats
            results['validation_results']['labels'] = label_stats
            results['statistics'] = self._calculate_statistics()
            
        results['issues'] = self.issues
        results['recommendations'] = self._generate_recommendations()
        
        logger.info("Dataset validation completed")
        return results
        
    def _validate_structure(self) -> bool:
        """Validate dataset directory structure"""
        logger.info("Validating directory structure...")
        
        required_dirs = [
            'images/train', 'images/val', 'images/test',
            'labels/train', 'labels/val', 'labels/test'
        ]
        
        structure_valid = True
        
        for dir_path in required_dirs:
            full_path = self.dataset_path / dir_path
            if not full_path.exists():
                self.issues.append(f"Missing directory: {dir_path}")
                structure_valid = False
            elif not full_path.is_dir():
                self.issues.append(f"Path exists but is not a directory: {dir_path}")
                structure_valid = False
                
        return structure_valid
        
    def _validate_images(self) -> Dict[str, Any]:
        """Validate image files"""
        logger.info("Validating images...")
        
        image_stats = {
            'total_images': 0,
            'valid_images': 0,
            'invalid_images': 0,
            'resolution_stats': defaultdict(int),
            'format_stats': defaultdict(int),
            'size_stats': {'min': float('inf'), 'max': 0, 'avg': 0}
        }
        
        splits = ['train', 'val', 'test']
        total_size = 0
        
        for split in splits:
            images_dir = self.dataset_path / 'images' / split
            if not images_dir.exists():
                continue
                
            image_files = list(images_dir.glob('*.jpg')) + list(images_dir.glob('*.png'))
            
            for img_path in image_files:
                image_stats['total_images'] += 1
                
                # Check if image can be loaded
                try:
                    image = cv2.imread(str(img_path))
                    if image is None:
                        self.issues.append(f"Cannot load image: {img_path}")
                        image_stats['invalid_images'] += 1
                        continue
                        
                    # Image statistics
                    h, w = image.shape[:2]
                    resolution = f"{w}x{h}"
                    image_stats['resolution_stats'][resolution] += 1
                    
                    # File format
                    image_stats['format_stats'][img_path.suffix.lower()] += 1
                    
                    # File size
                    file_size = img_path.stat().st_size
                    total_size += file_size
                    image_stats['size_stats']['min'] = min(image_stats['size_stats']['min'], file_size)
                    image_stats['size_stats']['max'] = max(image_stats['size_stats']['max'], file_size)
                    
                    # Quality checks
                    if w < 640 or h < 480:
                        self.issues.append(f"Low resolution image: {img_path} ({w}x{h})")
                        
                    if file_size > 5 * 1024 * 1024:  # 5MB
                        self.issues.append(f"Large file size: {img_path} ({file_size // 1024 // 1024}MB)")
                        
                    # Check brightness
                    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                    mean_brightness = np.mean(gray)
                    
                    if mean_brightness < 30:
                        self.issues.append(f"Very dark image: {img_path} (brightness: {mean_brightness:.1f})")
                    elif mean_brightness > 220:
                        self.issues.append(f"Very bright image: {img_path} (brightness: {mean_brightness:.1f})")
                        
                    image_stats['valid_images'] += 1
                    
                except Exception as e:
                    self.issues.append(f"Error processing image {img_path}: {e}")
                    image_stats['invalid_images'] += 1
                    
        # Calculate average file size
        if image_stats['total_images'] > 0:
            image_stats['size_stats']['avg'] = total_size / image_stats['total_images']
        else:
            image_stats['size_stats'] = {'min': 0, 'max': 0, 'avg': 0}
            
        return image_stats
        
    def _validate_labels(self) -> Dict[str, Any]:
        """Validate label files and annotations"""
        logger.info("Validating labels...")
        
        label_stats = {
            'total_labels': 0,
            'valid_labels': 0,
            'invalid_labels': 0,
            'orphaned_labels': 0,
            'missing_labels': 0,
            'annotation_stats': {
                'total_annotations': 0,
                'class_distribution': defaultdict(int),
                'bbox_issues': 0,
                'format_errors': 0
            }
        }
        
        splits = ['train', 'val', 'test']
        
        for split in splits:
            images_dir = self.dataset_path / 'images' / split
            labels_dir = self.dataset_path / 'labels' / split
            
            if not images_dir.exists() or not labels_dir.exists():
                continue
                
            # Get all image and label files
            image_files = set(f.stem for f in images_dir.glob('*.jpg')) | set(f.stem for f in images_dir.glob('*.png'))
            label_files = set(f.stem for f in labels_dir.glob('*.txt'))
            
            # Check for orphaned labels (no corresponding image)
            orphaned = label_files - image_files
            for orphan in orphaned:
                self.issues.append(f"Orphaned label file: {split}/{orphan}.txt")
                label_stats['orphaned_labels'] += 1
                
            # Check for missing labels (image without label)
            missing = image_files - label_files
            for missing_label in missing:
                self.issues.append(f"Missing label file: {split}/{missing_label}.txt")
                label_stats['missing_labels'] += 1
                
            # Validate individual label files
            for label_file in labels_dir.glob('*.txt'):
                label_stats['total_labels'] += 1
                
                try:
                    with open(label_file, 'r') as f:
                        lines = f.readlines()
                        
                    valid_label = True
                    
                    for line_num, line in enumerate(lines, 1):
                        line = line.strip()
                        if not line:
                            continue
                            
                        parts = line.split()
                        
                        # Check format
                        if len(parts) != 5:
                            self.issues.append(f"Invalid format in {label_file}:{line_num} - Expected 5 values, got {len(parts)}")
                            label_stats['annotation_stats']['format_errors'] += 1
                            valid_label = False
                            continue
                            
                        try:
                            class_id = int(parts[0])
                            x_center, y_center, width, height = map(float, parts[1:5])
                            
                            # Validate class ID
                            if class_id not in self.class_names:
                                self.issues.append(f"Invalid class ID in {label_file}:{line_num} - {class_id}")
                                valid_label = False
                                
                            # Validate bbox coordinates (should be 0-1)
                            if not (0 <= x_center <= 1 and 0 <= y_center <= 1 and 0 < width <= 1 and 0 < height <= 1):
                                self.issues.append(f"Invalid bbox coordinates in {label_file}:{line_num} - ({x_center:.3f}, {y_center:.3f}, {width:.3f}, {height:.3f})")
                                label_stats['annotation_stats']['bbox_issues'] += 1
                                valid_label = False
                                
                            # Check for reasonable bbox size
                            if width < 0.001 or height < 0.001:
                                self.issues.append(f"Extremely small bbox in {label_file}:{line_num} - {width:.6f}x{height:.6f}")
                                
                            if width > 0.8 or height > 0.8:
                                self.issues.append(f"Very large bbox in {label_file}:{line_num} - {width:.3f}x{height:.3f}")
                                
                            # Update statistics
                            label_stats['annotation_stats']['total_annotations'] += 1
                            label_stats['annotation_stats']['class_distribution'][class_id] += 1
                            
                        except ValueError as e:
                            self.issues.append(f"Invalid numeric values in {label_file}:{line_num} - {e}")
                            label_stats['annotation_stats']['format_errors'] += 1
                            valid_label = False
                            
                    if valid_label:
                        label_stats['valid_labels'] += 1
                    else:
                        label_stats['invalid_labels'] += 1
                        
                except Exception as e:
                    self.issues.append(f"Error reading label file {label_file}: {e}")
                    label_stats['invalid_labels'] += 1
                    
        return label_stats
        
    def _calculate_statistics(self) -> Dict[str, Any]:
        """Calculate overall dataset statistics"""
        stats = {
            'summary': {},
            'class_balance': {},
            'split_distribution': {},
            'quality_score': 0.0
        }
        
        # Calculate split distribution
        for split in ['train', 'val', 'test']:
            images_dir = self.dataset_path / 'images' / split
            if images_dir.exists():
                image_count = len(list(images_dir.glob('*.jpg')) + list(images_dir.glob('*.png')))
                stats['split_distribution'][split] = image_count
                
        total_images = sum(stats['split_distribution'].values())
        stats['summary']['total_images'] = total_images
        
        # Calculate class balance (from validation results if available)
        # This would be populated during label validation
        
        # Calculate quality score based on issues
        issue_penalty = min(len(self.issues) * 2, 50)  # Max 50% penalty
        stats['quality_score'] = max(0, 100 - issue_penalty)
        
        return stats
        
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on validation results"""
        recommendations = []
        
        # Check for common issues and suggest fixes
        if any("Missing label file" in issue for issue in self.issues):
            recommendations.append("Consider creating empty label files for images without annotations or remove images that don't contain vehicles")
            
        if any("Low resolution" in issue for issue in self.issues):
            recommendations.append("Increase image resolution to at least 640x480 for better detection accuracy")
            
        if any("Very dark" in issue or "Very bright" in issue for issue in self.issues):
            recommendations.append("Improve image exposure and lighting conditions during collection")
            
        if any("Invalid bbox coordinates" in issue for issue in self.issues):
            recommendations.append("Review annotation guidelines and retrain annotators on proper YOLO format")
            
        if any("Extremely small bbox" in issue for issue in self.issues):
            recommendations.append("Remove annotations for vehicles that are too small or distant to be reliably detected")
            
        # Check dataset balance
        total_images = sum(len(list((self.dataset_path / 'images' / split).glob('*'))) 
                          for split in ['train', 'val', 'test'] 
                          if (self.dataset_path / 'images' / split).exists())
                          
        if total_images < 1000:
            recommendations.append("Collect more data - aim for at least 1000+ images per scenario type")
            
        if total_images < 500:
            recommendations.append("Dataset is too small for robust training - consider using pre-trained models or collecting significantly more data")
            
        return recommendations
        
    def save_report(self, output_path: str, validation_results: Dict[str, Any]):
        """Save validation report to file"""
        output_path = Path(output_path)
        
        # Save JSON report
        json_path = output_path.with_suffix('.json')
        with open(json_path, 'w') as f:
            json.dump(validation_results, f, indent=2)
            
        # Save human-readable report
        txt_path = output_path.with_suffix('.txt')
        with open(txt_path, 'w') as f:
            f.write("CityFlux Dataset Validation Report\\n")
            f.write("=" * 50 + "\\n\\n")
            
            f.write(f"Dataset Path: {validation_results['dataset_path']}\\n")
            f.write(f"Validation Time: {validation_results['timestamp']}\\n\\n")
            
            # Summary
            stats = validation_results.get('statistics', {})
            f.write("Dataset Summary:\\n")
            f.write("-" * 20 + "\\n")
            if 'summary' in stats:
                f.write(f"Total Images: {stats['summary'].get('total_images', 'N/A')}\\n")
            if 'split_distribution' in stats:
                for split, count in stats['split_distribution'].items():
                    f.write(f"{split.capitalize()} Split: {count} images\\n")
            f.write(f"Quality Score: {stats.get('quality_score', 'N/A')}/100\\n\\n")
            
            # Issues
            f.write(f"Issues Found ({len(validation_results['issues'])}):\\n")
            f.write("-" * 20 + "\\n")
            for issue in validation_results['issues']:
                f.write(f"• {issue}\\n")
            f.write("\\n")
            
            # Recommendations
            f.write("Recommendations:\\n")
            f.write("-" * 15 + "\\n")
            for rec in validation_results['recommendations']:
                f.write(f"• {rec}\\n")
                
        logger.info(f"Validation report saved to {json_path} and {txt_path}")

def validate_dataset_main():
    """Main function for dataset validation"""
    import argparse
    
    parser = argparse.ArgumentParser(description='CityFlux Dataset Validation Tool')
    parser.add_argument('dataset_path', help='Path to dataset directory')
    parser.add_argument('--output', '-o', default='validation_report', help='Output report path prefix')
    
    args = parser.parse_args()
    
    # Run validation
    validator = DatasetValidator(args.dataset_path)
    results = validator.validate_dataset()
    
    # Save report
    validator.save_report(args.output, results)
    
    # Print summary
    print(f"\\n{'='*60}")
    print("DATASET VALIDATION SUMMARY")
    print(f"{'='*60}")
    print(f"Quality Score: {results['statistics'].get('quality_score', 'N/A')}/100")
    print(f"Issues Found: {len(results['issues'])}")
    print(f"Recommendations: {len(results['recommendations'])}")
    print(f"\\nDetailed report saved to: {args.output}.json")
    
    if results['statistics'].get('quality_score', 0) >= 80:
        print("\\n✅ Dataset quality is GOOD - ready for training!")
    elif results['statistics'].get('quality_score', 0) >= 60:
        print("\\n⚠️  Dataset quality is MODERATE - consider improvements before training")
    else:
        print("\\n❌ Dataset quality is POOR - significant improvements needed before training")

if __name__ == "__main__":
    validate_dataset_main()