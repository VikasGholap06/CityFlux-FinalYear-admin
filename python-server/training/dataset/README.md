# CityFlux Vehicle Counting Dataset

## Overview
This dataset is designed for training robust YOLO models for vehicle counting in Indian parking and traffic scenarios.

## Directory Structure
```
dataset/
├── images/
│   ├── train/          # Training images (70%)
│   ├── val/            # Validation images (20%) 
│   └── test/           # Test images (10%)
├── labels/
│   ├── train/          # Training labels (YOLO format)
│   ├── val/            # Validation labels (YOLO format)
│   └── test/           # Test labels (YOLO format)
└── classes.yaml        # Class configuration
```

## Vehicle Classes (0-indexed)
- **0: car** - Cars, sedans, hatchbacks, SUVs
- **1: bike** - Motorcycles, scooters, bicycles (normalized)
- **2: truck** - Trucks, heavy vehicles, commercial vehicles
- **3: bus** - Buses, minibuses, large passenger vehicles

## Annotation Format
YOLO format (.txt files):
```
class_id center_x center_y width height
```
All coordinates are normalized (0.0 to 1.0):
- center_x, center_y: Center point of bounding box
- width, height: Width and height of bounding box

## Data Collection Guidelines

### Image Requirements
- **Resolution**: Minimum 640x480, preferably 1280x720 or higher
- **Format**: JPG, PNG (JPG preferred for smaller file size)
- **Quality**: Good lighting, minimal blur
- **Diversity**: Various angles, lighting conditions, weather

### Scenarios to Include
1. **Parking Scenarios**
   - Indoor parking garages
   - Outdoor parking lots
   - Street-side parking
   - Residential parking areas
   
2. **Traffic Scenarios**
   - Urban roads with mixed traffic
   - Highway traffic
   - Intersection views
   - Traffic jams/congestion

3. **Environmental Conditions**
   - Daytime (morning, noon, evening)
   - Night time with artificial lighting
   - Overcast/cloudy conditions
   - Rainy conditions (if possible)

4. **Camera Perspectives**
   - Overhead/top-down views (CCTV style)
   - Angled views (30-60 degrees)
   - Side views (traffic monitoring)
   - Partial occlusion scenarios

### Annotation Guidelines
1. **Bounding Boxes**: Tight around vehicle body, exclude shadows
2. **Partial Vehicles**: Include if >50% visible
3. **Overlapping Vehicles**: Annotate all visible vehicles
4. **Class Consistency**: 
   - Cars: Include all 4-wheeled passenger vehicles
   - Bikes: Motorcycles, scooters, bicycles (2-wheeled)
   - Trucks: Commercial vehicles, pickup trucks
   - Buses: Public transport, school buses

## Tools for Annotation
- **LabelImg**: Simple YOLO annotation tool
- **Roboflow**: Web-based annotation with augmentation
- **CVAT**: Advanced annotation platform
- **Label Studio**: Open-source annotation tool

## Dataset Quality Checks
Before training, verify:
- [ ] Balanced class distribution
- [ ] No duplicate images
- [ ] Consistent annotation quality
- [ ] Proper train/val/test splits
- [ ] No data leakage between splits

## Augmentation Strategy
Planned augmentations during training:
- Horizontal flip (50% probability)
- Random rotation (±10 degrees)
- Random brightness (±20%)
- Random contrast (±20%)
- Random saturation (±20%)
- Gaussian blur (occasional)
- Cutout/Mixup (advanced techniques)

## Target Metrics
- **mAP@0.5**: >0.85 (85% mean Average Precision)
- **Precision**: >0.90 per class
- **Recall**: >0.80 per class
- **Inference Speed**: <50ms per frame on GPU