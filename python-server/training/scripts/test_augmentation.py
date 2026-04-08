#!/usr/bin/env python3
"""
Simple augmentation test without dependencies
Tests core augmentation functionality with basic OpenCV transforms
"""

import cv2
import numpy as np
import random
from pathlib import Path
import json

class SimpleAugmentationPipeline:
    """Simplified augmentation pipeline using only OpenCV and NumPy"""
    
    def __init__(self):
        """Initialize with basic transforms"""
        self.transforms = [
            self.horizontal_flip,
            self.brightness_contrast,
            self.gaussian_noise,
            self.rotation,
            self.blur
        ]
        
    def horizontal_flip(self, image, bboxes):
        """Horizontal flip with bbox adjustment"""
        if random.random() > 0.5:
            image = cv2.flip(image, 1)
            # Flip bboxes horizontally
            flipped_bboxes = []
            for bbox in bboxes:
                cx, cy, w, h = bbox
                cx = 1.0 - cx  # Flip x coordinate
                flipped_bboxes.append([cx, cy, w, h])
            return image, flipped_bboxes
        return image, bboxes
        
    def brightness_contrast(self, image, bboxes):
        """Random brightness and contrast adjustment"""
        if random.random() > 0.5:
            alpha = random.uniform(0.8, 1.2)  # Contrast
            beta = random.uniform(-20, 20)     # Brightness
            image = cv2.convertScaleAbs(image, alpha=alpha, beta=beta)
        return image, bboxes
        
    def gaussian_noise(self, image, bboxes):
        """Add Gaussian noise"""
        if random.random() > 0.7:
            noise = np.random.normal(0, 25, image.shape).astype(np.uint8)
            image = cv2.add(image, noise)
        return image, bboxes
        
    def rotation(self, image, bboxes):
        """Small rotation augmentation"""
        if random.random() > 0.6:
            angle = random.uniform(-10, 10)
            h, w = image.shape[:2]
            center = (w // 2, h // 2)
            
            # Rotation matrix
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            image = cv2.warpAffine(image, M, (w, h))
            
            # Note: bbox rotation is complex, keeping original for simplicity
        return image, bboxes
        
    def blur(self, image, bboxes):
        """Random blur"""
        if random.random() > 0.8:
            kernel_size = random.choice([3, 5])
            image = cv2.GaussianBlur(image, (kernel_size, kernel_size), 0)
        return image, bboxes
        
    def augment_image(self, image, bboxes):
        """Apply random augmentations"""
        # Apply random subset of transforms
        num_transforms = random.randint(1, min(3, len(self.transforms)))
        selected_transforms = random.sample(self.transforms, num_transforms)
        
        for transform in selected_transforms:
            image, bboxes = transform(image, bboxes)
            
        return image, bboxes

def test_simple_augmentation():
    """Test simple augmentation pipeline"""
    print("Testing Simple Augmentation Pipeline...")
    
    # Initialize pipeline
    pipeline = SimpleAugmentationPipeline()
    
    # Test paths
    sample_dir = Path("d:/CITY-FluxADMIN/cityflux-admin/python-server/training/sample_data")
    output_dir = Path("d:/CITY-FluxADMIN/cityflux-admin/python-server/training/simple_augmented")
    
    input_images = sample_dir / "images"
    input_labels = sample_dir / "labels"
    output_images = output_dir / "images"
    output_labels = output_dir / "labels"
    
    # Create output directories
    output_images.mkdir(parents=True, exist_ok=True)
    output_labels.mkdir(parents=True, exist_ok=True)
    
    # Find input images
    image_files = list(input_images.glob("*.jpg"))
    print(f"Found {len(image_files)} input images")
    
    stats = {"original": len(image_files), "augmented": 0, "errors": 0}
    
    # Process each image
    for img_path in image_files:
        try:
            # Load image
            image = cv2.imread(str(img_path))
            if image is None:
                print(f"Failed to load {img_path}")
                stats["errors"] += 1
                continue
                
            # Load labels
            label_path = input_labels / f"{img_path.stem}.txt"
            bboxes = []
            class_labels = []
            
            if label_path.exists():
                with open(label_path, 'r') as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) >= 5:
                            class_id = int(parts[0])
                            bbox = [float(x) for x in parts[1:5]]
                            class_labels.append(class_id)
                            bboxes.append(bbox)
            
            # Copy original
            orig_img_path = output_images / img_path.name
            cv2.imwrite(str(orig_img_path), image)
            
            if label_path.exists():
                orig_label_path = output_labels / f"{img_path.stem}.txt"
                with open(label_path, 'r') as src, open(orig_label_path, 'w') as dst:
                    dst.write(src.read())
            
            # Generate augmented versions
            for aug_idx in range(3):  # 3 augmented versions per image
                aug_image, aug_bboxes = pipeline.augment_image(image.copy(), bboxes.copy())
                
                # Save augmented image
                aug_img_name = f"{img_path.stem}_aug_{aug_idx:03d}.jpg"
                aug_img_path = output_images / aug_img_name
                cv2.imwrite(str(aug_img_path), aug_image)
                
                # Save augmented labels
                if aug_bboxes:
                    aug_label_path = output_labels / f"{img_path.stem}_aug_{aug_idx:03d}.txt"
                    with open(aug_label_path, 'w') as f:
                        for class_id, bbox in zip(class_labels, aug_bboxes):
                            f.write(f"{class_id} {bbox[0]:.6f} {bbox[1]:.6f} {bbox[2]:.6f} {bbox[3]:.6f}\n")
                
                stats["augmented"] += 1
                
        except Exception as e:
            print(f"Error processing {img_path}: {e}")
            stats["errors"] += 1
            
    print(f"\nAugmentation Results:")
    print(f"Original images: {stats['original']}")
    print(f"Augmented images: {stats['augmented']}")
    print(f"Errors: {stats['errors']}")
    
    # Save statistics
    stats_path = output_dir / "augmentation_stats.json"
    with open(stats_path, 'w') as f:
        json.dump(stats, f, indent=2)
        
    print(f"Statistics saved to: {stats_path}")
    
    # Verify output
    final_images = list(output_images.glob("*.jpg"))
    final_labels = list(output_labels.glob("*.txt"))
    
    print(f"\nFinal count:")
    print(f"Total images: {len(final_images)}")
    print(f"Total labels: {len(final_labels)}")
    print(f"Augmentation ratio: {len(final_images) / stats['original']:.1f}x")
    
    return stats

if __name__ == "__main__":
    stats = test_simple_augmentation()
    print("Simple augmentation test completed!")