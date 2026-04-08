#!/usr/bin/env python3
"""
Setup script for creating YOLO training directory structure
"""
import os

def create_training_structure():
    base_dir = r"d:\CITY-FluxADMIN\cityflux-admin\python-server\training"
    
    # Directory structure
    directories = [
        "dataset/images/train",
        "dataset/images/val", 
        "dataset/images/test",
        "dataset/labels/train",
        "dataset/labels/val",
        "dataset/labels/test",
        "models",
        "configs", 
        "scripts",
        "logs"
    ]
    
    print("Creating training directory structure...")
    
    for dir_path in directories:
        full_path = os.path.join(base_dir, dir_path)
        os.makedirs(full_path, exist_ok=True)
        print(f"Created: {full_path}")
    
    # Create placeholder files
    placeholders = [
        ("dataset/images/train/.gitkeep", "# Training images directory\n# Place training images here (JPG, PNG formats)"),
        ("dataset/images/val/.gitkeep", "# Validation images directory\n# Place validation images here (JPG, PNG formats)"),
        ("dataset/images/test/.gitkeep", "# Test images directory\n# Place test images here (JPG, PNG formats)"),
        ("dataset/labels/train/.gitkeep", "# Training labels directory\n# Place YOLO format label files here (.txt)\n# Format: class_id center_x center_y width height (normalized 0-1)"),
        ("dataset/labels/val/.gitkeep", "# Validation labels directory\n# Place YOLO format label files here (.txt)\n# Format: class_id center_x center_y width height (normalized 0-1)"),
        ("dataset/labels/test/.gitkeep", "# Test labels directory\n# Place YOLO format label files here (.txt)\n# Format: class_id center_x center_y width height (normalized 0-1)"),
    ]
    
    for file_path, content in placeholders:
        full_path = os.path.join(base_dir, file_path)
        with open(full_path, 'w') as f:
            f.write(content)
        print(f"Created placeholder: {full_path}")
    
    print("\nTraining directory structure created successfully!")
    print("\nStructure:")
    print("training/")
    print("  ├── dataset/")
    print("  │   ├── images/")
    print("  │   │   ├── train/")
    print("  │   │   ├── val/")
    print("  │   │   └── test/")
    print("  │   └── labels/")
    print("  │       ├── train/")
    print("  │       ├── val/")
    print("  │       └── test/")
    print("  ├── models/")
    print("  ├── configs/")
    print("  ├── scripts/")
    print("  └── logs/")

if __name__ == "__main__":
    create_training_structure()