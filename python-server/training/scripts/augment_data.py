#!/usr/bin/env python3
"""
CityFlux Data Augmentation Pipeline
Advanced augmentation pipeline using Albumentations for robust vehicle detection
"""

import os
import sys
import yaml
import argparse
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
import logging
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import json

# Add project root to path
current_dir = Path(__file__).parent
project_root = current_dir.parent
sys.path.append(str(project_root))

try:
    import albumentations as A
    from albumentations.pytorch import ToTensorV2
except ImportError:
    print("ERROR: albumentations not installed. Please install with: pip install albumentations")
    sys.exit(1)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class YOLOAugmentationPipeline:
    """Advanced augmentation pipeline for YOLO vehicle detection dataset"""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize augmentation pipeline"""
        self.config = self._load_config(config_path) if config_path else self._get_default_config()
        self.augmentation_pipeline = self._build_augmentation_pipeline()
        
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load augmentation configuration from YAML file"""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
            
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default augmentation configuration"""
        return {
            'output_multiplier': 3,  # Generate 3x more augmented images
            'image_size': 640,
            'augmentations': {
                'geometric': {
                    'horizontal_flip': {'prob': 0.5},
                    'vertical_flip': {'prob': 0.0},  # Vehicles don't flip vertically
                    'rotation': {'limit': 10, 'prob': 0.3},
                    'perspective': {'scale': 0.05, 'prob': 0.3},
                    'affine': {'scale': 0.1, 'translate_percent': 0.1, 'prob': 0.3}
                },
                'photometric': {
                    'brightness_contrast': {'brightness_limit': 0.2, 'contrast_limit': 0.2, 'prob': 0.5},
                    'hue_saturation': {'hue_shift_limit': 20, 'sat_shift_limit': 30, 'val_shift_limit': 20, 'prob': 0.5},
                    'gamma': {'gamma_limit': [80, 120], 'prob': 0.3},
                    'clahe': {'clip_limit': 2.0, 'prob': 0.3}
                },
                'weather': {
                    'rain': {'prob': 0.1},
                    'fog': {'prob': 0.1},
                    'sun_flare': {'prob': 0.05},
                    'shadow': {'prob': 0.2}
                },
                'noise': {
                    'gaussian_noise': {'var_limit': [10, 50], 'prob': 0.2},
                    'blur': {'blur_limit': 3, 'prob': 0.2}
                }
            }
        }
        
    def _build_augmentation_pipeline(self) -> A.Compose:
        """Build Albumentations augmentation pipeline"""
        transforms = []
        aug_config = self.config.get('augmentations', {})
        
        # Geometric transformations
        geom_config = aug_config.get('geometric', {})
        
        if 'horizontal_flip' in geom_config:
            transforms.append(A.HorizontalFlip(p=geom_config['horizontal_flip']['prob']))
            
        if 'vertical_flip' in geom_config:
            transforms.append(A.VerticalFlip(p=geom_config['vertical_flip']['prob']))
            
        if 'rotation' in geom_config:
            rot_config = geom_config['rotation']
            transforms.append(A.Rotate(
                limit=rot_config['limit'],
                p=rot_config['prob'],
                border_mode=cv2.BORDER_CONSTANT,
                value=0
            ))
            
        if 'perspective' in geom_config:
            persp_config = geom_config['perspective']
            transforms.append(A.Perspective(
                scale=persp_config['scale'],
                p=persp_config['prob']
            ))
            
        if 'affine' in geom_config:
            affine_config = geom_config['affine']
            transforms.append(A.Affine(
                scale=affine_config['scale'],
                translate_percent=affine_config['translate_percent'],
                p=affine_config['prob'],
                mode=cv2.BORDER_CONSTANT,
                cval=0
            ))
            
        # Photometric transformations
        photo_config = aug_config.get('photometric', {})
        
        if 'brightness_contrast' in photo_config:
            bc_config = photo_config['brightness_contrast']
            transforms.append(A.RandomBrightnessContrast(
                brightness_limit=bc_config['brightness_limit'],
                contrast_limit=bc_config['contrast_limit'],
                p=bc_config['prob']
            ))
            
        if 'hue_saturation' in photo_config:
            hs_config = photo_config['hue_saturation']
            transforms.append(A.HueSaturationValue(
                hue_shift_limit=hs_config['hue_shift_limit'],
                sat_shift_limit=hs_config['sat_shift_limit'],
                val_shift_limit=hs_config['val_shift_limit'],
                p=hs_config['prob']
            ))
            
        if 'gamma' in photo_config:
            gamma_config = photo_config['gamma']
            transforms.append(A.RandomGamma(
                gamma_limit=gamma_config['gamma_limit'],
                p=gamma_config['prob']
            ))
            
        if 'clahe' in photo_config:
            clahe_config = photo_config['clahe']
            transforms.append(A.CLAHE(
                clip_limit=clahe_config['clip_limit'],
                p=clahe_config['prob']
            ))
            
        # Weather augmentations
        weather_config = aug_config.get('weather', {})
        
        if 'rain' in weather_config:
            transforms.append(A.RandomRain(p=weather_config['rain']['prob']))
            
        if 'fog' in weather_config:
            transforms.append(A.RandomFog(p=weather_config['fog']['prob']))
            
        if 'sun_flare' in weather_config:
            transforms.append(A.RandomSunFlare(p=weather_config['sun_flare']['prob']))
            
        if 'shadow' in weather_config:
            transforms.append(A.RandomShadow(p=weather_config['shadow']['prob']))
            
        # Noise and blur
        noise_config = aug_config.get('noise', {})
        
        if 'gaussian_noise' in noise_config:
            noise_cfg = noise_config['gaussian_noise']
            transforms.append(A.GaussNoise(
                var_limit=noise_cfg['var_limit'],
                p=noise_cfg['prob']
            ))
            
        if 'blur' in noise_config:
            blur_cfg = noise_config['blur']
            transforms.append(A.OneOf([
                A.MotionBlur(blur_limit=blur_cfg['blur_limit']),
                A.MedianBlur(blur_limit=blur_cfg['blur_limit']),
                A.GaussianBlur(blur_limit=blur_cfg['blur_limit'])
            ], p=blur_cfg['prob']))
            
        # Additional augmentations for robustness
        transforms.extend([
            A.OneOf([
                A.OpticalDistortion(p=0.3),
                A.GridDistortion(p=0.1),
                A.PiecewiseAffine(p=0.3),
            ], p=0.2),
            
            A.OneOf([
                A.Sharpen(),
                A.Emboss(),
                A.RandomBrightnessContrast(),
            ], p=0.3),
            
            # Cutout for occlusion robustness
            A.CoarseDropout(
                max_holes=8, 
                max_height=32, 
                max_width=32, 
                min_holes=1, 
                min_height=8, 
                min_width=8, 
                fill_value=0, 
                p=0.2
            )
        ])
        
        return A.Compose(
            transforms,
            bbox_params=A.BboxParams(
                format='yolo',
                label_fields=['class_labels'],
                min_visibility=0.3  # Keep bboxes with at least 30% visibility
            )
        )
        
    def augment_image_with_labels(self, 
                                 image: np.ndarray, 
                                 bboxes: List[List[float]], 
                                 class_labels: List[int]) -> Tuple[np.ndarray, List[List[float]], List[int]]:
        """
        Augment single image with bounding boxes
        
        Args:
            image: Input image (H, W, C)
            bboxes: YOLO format bboxes [[x_center, y_center, width, height], ...]
            class_labels: Class labels for each bbox
            
        Returns:
            Tuple of (augmented_image, augmented_bboxes, augmented_class_labels)
        """
        try:
            augmented = self.augmentation_pipeline(
                image=image,
                bboxes=bboxes,
                class_labels=class_labels
            )
            
            return (
                augmented['image'],
                augmented['bboxes'],
                augmented['class_labels']
            )
        except Exception as e:
            logger.warning(f"Augmentation failed: {e}. Returning original.")
            return image, bboxes, class_labels
            
    def load_yolo_labels(self, label_path: Path) -> Tuple[List[List[float]], List[int]]:
        """Load YOLO format labels from text file"""
        bboxes = []
        class_labels = []
        
        if label_path.exists():
            with open(label_path, 'r') as f:
                for line in f.readlines():
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        class_id = int(parts[0])
                        bbox = [float(x) for x in parts[1:5]]
                        class_labels.append(class_id)
                        bboxes.append(bbox)
                        
        return bboxes, class_labels
        
    def save_yolo_labels(self, 
                        label_path: Path, 
                        bboxes: List[List[float]], 
                        class_labels: List[int]):
        """Save YOLO format labels to text file"""
        with open(label_path, 'w') as f:
            for bbox, class_id in zip(bboxes, class_labels):
                line = f"{class_id} {' '.join(map(str, bbox))}\\n"
                f.write(line)
                
    def augment_dataset(self, 
                       input_images_dir: Path, 
                       input_labels_dir: Path,
                       output_images_dir: Path,
                       output_labels_dir: Path,
                       num_workers: int = 4) -> Dict[str, int]:
        """
        Augment entire dataset with multiprocessing
        
        Returns:
            Statistics about augmentation process
        """
        # Create output directories
        output_images_dir.mkdir(parents=True, exist_ok=True)
        output_labels_dir.mkdir(parents=True, exist_ok=True)
        
        # Find all images
        image_extensions = ['.jpg', '.jpeg', '.png', '.bmp']
        image_files = []
        for ext in image_extensions:
            image_files.extend(list(input_images_dir.glob(f'*{ext}')))
            
        logger.info(f"Found {len(image_files)} images to augment")
        
        if len(image_files) == 0:
            logger.warning("No images found in input directory")
            return {'original': 0, 'augmented': 0, 'errors': 0}
            
        # Copy original images first
        logger.info("Copying original images...")
        for img_path in tqdm(image_files, desc="Copying originals"):
            self._copy_original_files(img_path, input_labels_dir, output_images_dir, output_labels_dir)
            
        # Generate augmented images
        output_multiplier = self.config.get('output_multiplier', 3)
        total_augmentations = len(image_files) * output_multiplier
        
        logger.info(f"Generating {total_augmentations} augmented images...")
        
        # Prepare tasks for parallel processing
        tasks = []
        for img_path in image_files:
            for aug_idx in range(output_multiplier):
                tasks.append((img_path, input_labels_dir, output_images_dir, output_labels_dir, aug_idx))
                
        # Process with thread pool
        stats = {'original': len(image_files), 'augmented': 0, 'errors': 0}
        
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [executor.submit(self._process_single_augmentation, task) for task in tasks]
            
            for future in tqdm(as_completed(futures), total=len(futures), desc="Augmenting"):
                try:
                    success = future.result()
                    if success:
                        stats['augmented'] += 1
                    else:
                        stats['errors'] += 1
                except Exception as e:
                    logger.error(f"Augmentation task failed: {e}")
                    stats['errors'] += 1
                    
        logger.info(f"Augmentation completed. Original: {stats['original']}, "
                   f"Augmented: {stats['augmented']}, Errors: {stats['errors']}")
                   
        return stats
        
    def _copy_original_files(self, 
                           img_path: Path,
                           input_labels_dir: Path,
                           output_images_dir: Path, 
                           output_labels_dir: Path):
        """Copy original image and label files to output directory"""
        import shutil
        
        # Copy image
        output_img_path = output_images_dir / img_path.name
        shutil.copy2(img_path, output_img_path)
        
        # Copy corresponding label if exists
        label_path = input_labels_dir / f"{img_path.stem}.txt"
        if label_path.exists():
            output_label_path = output_labels_dir / f"{img_path.stem}.txt"
            shutil.copy2(label_path, output_label_path)
            
    def _process_single_augmentation(self, task: Tuple) -> bool:
        """Process single augmentation task"""
        img_path, input_labels_dir, output_images_dir, output_labels_dir, aug_idx = task
        
        try:
            # Load image
            image = cv2.imread(str(img_path))
            if image is None:
                logger.warning(f"Failed to load image: {img_path}")
                return False
                
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Load labels
            label_path = input_labels_dir / f"{img_path.stem}.txt"
            bboxes, class_labels = self.load_yolo_labels(label_path)
            
            # Apply augmentation
            aug_image, aug_bboxes, aug_class_labels = self.augment_image_with_labels(
                image, bboxes, class_labels
            )
            
            # Save augmented image
            output_img_name = f"{img_path.stem}_aug_{aug_idx:03d}{img_path.suffix}"
            output_img_path = output_images_dir / output_img_name
            
            aug_image_bgr = cv2.cvtColor(aug_image, cv2.COLOR_RGB2BGR)
            cv2.imwrite(str(output_img_path), aug_image_bgr)
            
            # Save augmented labels
            if aug_bboxes:  # Only save if there are remaining bboxes
                output_label_path = output_labels_dir / f"{img_path.stem}_aug_{aug_idx:03d}.txt"
                self.save_yolo_labels(output_label_path, aug_bboxes, aug_class_labels)
                
            return True
            
        except Exception as e:
            logger.error(f"Failed to process {img_path} (aug {aug_idx}): {e}")
            return False
            
    def create_augmentation_config_template(self, output_path: str):
        """Create template configuration file for augmentation"""
        template_config = {
            'output_multiplier': 3,
            'image_size': 640,
            'num_workers': 4,
            'augmentations': {
                'geometric': {
                    'horizontal_flip': {'prob': 0.5},
                    'vertical_flip': {'prob': 0.0},
                    'rotation': {'limit': 10, 'prob': 0.3},
                    'perspective': {'scale': 0.05, 'prob': 0.3},
                    'affine': {'scale': 0.1, 'translate_percent': 0.1, 'prob': 0.3}
                },
                'photometric': {
                    'brightness_contrast': {'brightness_limit': 0.2, 'contrast_limit': 0.2, 'prob': 0.5},
                    'hue_saturation': {'hue_shift_limit': 20, 'sat_shift_limit': 30, 'val_shift_limit': 20, 'prob': 0.5},
                    'gamma': {'gamma_limit': [80, 120], 'prob': 0.3},
                    'clahe': {'clip_limit': 2.0, 'prob': 0.3}
                },
                'weather': {
                    'rain': {'prob': 0.1},
                    'fog': {'prob': 0.1}, 
                    'sun_flare': {'prob': 0.05},
                    'shadow': {'prob': 0.2}
                },
                'noise': {
                    'gaussian_noise': {'var_limit': [10, 50], 'prob': 0.2},
                    'blur': {'blur_limit': 3, 'prob': 0.2}
                }
            }
        }
        
        with open(output_path, 'w') as f:
            yaml.dump(template_config, f, indent=2)
            
        logger.info(f"Augmentation config template saved to {output_path}")

def main():
    """Main augmentation script"""
    parser = argparse.ArgumentParser(description='CityFlux Data Augmentation Pipeline')
    parser.add_argument('--input-images', '-i', required=True, help='Input images directory')
    parser.add_argument('--input-labels', '-l', required=True, help='Input labels directory')
    parser.add_argument('--output-images', '-oi', required=True, help='Output images directory')
    parser.add_argument('--output-labels', '-ol', required=True, help='Output labels directory')
    parser.add_argument('--config', '-c', help='Augmentation configuration YAML file')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Number of worker threads')
    parser.add_argument('--create-template', '-t', help='Create config template at specified path')
    
    args = parser.parse_args()
    
    if args.create_template:
        pipeline = YOLOAugmentationPipeline()
        pipeline.create_augmentation_config_template(args.create_template)
        return
        
    # Validate input paths
    input_images_dir = Path(args.input_images)
    input_labels_dir = Path(args.input_labels)
    
    if not input_images_dir.exists():
        logger.error(f"Input images directory does not exist: {input_images_dir}")
        sys.exit(1)
        
    if not input_labels_dir.exists():
        logger.error(f"Input labels directory does not exist: {input_labels_dir}")
        sys.exit(1)
        
    # Initialize pipeline
    pipeline = YOLOAugmentationPipeline(args.config)
    
    # Run augmentation
    stats = pipeline.augment_dataset(
        input_images_dir=input_images_dir,
        input_labels_dir=input_labels_dir,
        output_images_dir=Path(args.output_images),
        output_labels_dir=Path(args.output_labels),
        num_workers=args.workers
    )
    
    # Save statistics
    stats_path = Path(args.output_images).parent / 'augmentation_stats.json'
    with open(stats_path, 'w') as f:
        json.dump(stats, f, indent=2)
        
    logger.info(f"Augmentation statistics saved to {stats_path}")
    logger.info("Data augmentation pipeline completed successfully!")

if __name__ == "__main__":
    main()