# Training Scripts README
This directory contains comprehensive training scripts for CityFlux vehicle detection.

## Scripts Overview

### 1. `train.py` - Main Training Script
**Purpose**: Train YOLO models with comprehensive monitoring and validation
**Features**:
- Support for all YOLOv8 variants (n, s, m, l, x)
- Weights & Biases integration
- TensorBoard logging
- Automatic dataset validation
- Model export in multiple formats
- Comprehensive error handling

**Usage**:
```bash
python train.py --config ../configs/train_parking.yaml --name my_experiment
python train.py --config ../configs/train_traffic.yaml
python train.py --config validation.yaml --validate-only --weights best.pt
```

### 2. `compare_models.py` - Model Benchmarking
**Purpose**: Compare different YOLO variants for performance and accuracy
**Features**:
- Performance benchmarking (inference time, FPS, memory usage)
- Accuracy evaluation (mAP, precision, recall)
- Model comparison reports
- Deployment recommendations
- CSV and JSON output formats

**Usage**:
```bash
python compare_models.py --config ../configs/model_comparison.yaml
python compare_models.py --config ../configs/model_comparison.yaml --model nano
python compare_models.py --config ../configs/model_comparison.yaml --output results/comparison
```

### 3. `augment_data.py` - Data Augmentation Pipeline  
**Purpose**: Generate augmented training data for improved robustness
**Features**:
- Albumentations-based augmentation
- YOLO bbox preservation during transforms
- Geometric, photometric, weather, and noise augmentations
- Multi-threaded processing
- Configurable augmentation strategies

**Usage**:
```bash
# Create augmentation config template
python augment_data.py --create-template aug_config.yaml

# Run augmentation
python augment_data.py \\
  --input-images ../dataset/images/train \\
  --input-labels ../dataset/labels/train \\
  --output-images ../dataset/images/train_augmented \\
  --output-labels ../dataset/labels/train_augmented \\
  --config aug_config.yaml \\
  --workers 4
```

### 4. `workflow.py` - Training Workflow Manager
**Purpose**: Orchestrate complete training pipeline from data prep to evaluation  
**Features**:
- End-to-end workflow automation
- Step-by-step execution with error handling
- Workflow state persistence
- Configurable pipeline steps
- Resume capability

**Usage**:
```bash
# Create workflow template
python workflow.py --create-template workflow_config.yaml

# Run complete workflow
python workflow.py --config workflow_config.yaml

# Resume from checkpoint
python workflow.py --config workflow_config.yaml --resume
```

## Typical Training Workflow

### Step 1: Prepare Data Augmentation
```bash
python augment_data.py --create-template augmentation.yaml
# Edit augmentation.yaml as needed
python augment_data.py \\
  --input-images ../dataset/images/train \\
  --input-labels ../dataset/labels/train \\
  --output-images ../dataset/images/train_aug \\
  --output-labels ../dataset/labels/train_aug \\
  --config augmentation.yaml
```

### Step 2: Train Multiple Models
```bash
# Real-time model (YOLOv8n)
python train.py --config ../configs/train_traffic.yaml --name yolov8n_realtime

# Balanced model (YOLOv8s) 
python train.py --config ../configs/train_parking.yaml --name yolov8s_balanced

# High accuracy model (YOLOv8m)
python train.py --config ../configs/train_finetune.yaml --name yolov8m_accurate
```

### Step 3: Compare and Evaluate
```bash
python compare_models.py --config ../configs/model_comparison.yaml --output final_comparison
```

### Step 4: Automated Workflow (Alternative)
```bash
python workflow.py --create-template complete_workflow.yaml
python workflow.py --config complete_workflow.yaml
```

## Configuration Files Required

All scripts expect corresponding configuration files in `../configs/`:

- `train_parking.yaml` - Parking scenario training config
- `train_traffic.yaml` - Traffic scenario training config  
- `train_finetune.yaml` - Fine-tuning configuration
- `model_comparison.yaml` - Model benchmarking config
- `validation.yaml` - Validation settings
- `dataset.yaml` - Dataset paths and classes

## Output Structure

Training outputs are organized as:
```
logs/
├── experiments/
│   ├── yolov8n_realtime/
│   │   ├── weights/
│   │   │   ├── best.pt
│   │   │   └── last.pt
│   │   ├── plots/
│   │   └── training_config.yaml
│   └── yolov8s_balanced/
├── validation/
├── comparison_results/
└── workflow_state.json
```

## Dependencies

Required packages:
- `ultralytics>=8.0.0` - YOLOv8 framework
- `albumentations>=1.3.0` - Data augmentation  
- `opencv-python>=4.5.0` - Image processing
- `pandas>=1.3.0` - Data analysis
- `pyyaml>=6.0` - Configuration files
- `tqdm>=4.62.0` - Progress bars
- `wandb` (optional) - Experiment tracking

Install with:
```bash
pip install ultralytics albumentations opencv-python pandas pyyaml tqdm wandb
```

## GPU Support

All scripts support GPU acceleration:
- Automatic GPU detection
- CUDA memory management
- Mixed precision training (AMP)
- Batch size auto-adjustment

## Monitoring & Logging

### Built-in Logging
- Comprehensive console logging
- File-based log persistence  
- Training progress tracking
- Error handling and reporting

### Optional Integrations
- **Weights & Biases**: Set `wandb.enabled: true` in config
- **TensorBoard**: Logs saved to `logs/tensorboard/`

## Troubleshooting

### Common Issues
1. **CUDA Out of Memory**: Reduce batch size or use smaller model
2. **Dataset Not Found**: Check paths in `dataset.yaml`
3. **Augmentation Fails**: Reduce augmentation probability or disable specific transforms
4. **Training Stalls**: Check dataset integrity and label format

### Performance Optimization
- Use `--workers N` for multi-threaded data loading
- Enable mixed precision: `amp: true` in training config
- Use appropriate batch size for your GPU memory
- Consider multi-scale training: `multi_scale: true`

## Integration with CityFlux

Trained models can be integrated into the CityFlux detection system by:

1. **Replace model weights**: Copy `best.pt` to replace `yolov8n.pt`
2. **Update configuration**: Use unified config system in `../detection_config.yaml`
3. **Update thresholds**: Adjust confidence/IoU based on validation results  
4. **Test integration**: Use existing test scripts to validate performance