# CityFlux Vehicle Detection Data Collection Guide
**Comprehensive guide for collecting and annotating vehicle data for Indian parking and traffic scenarios**

---

## 🎯 **Collection Objectives**

### Target Dataset Size
- **Minimum**: 2,000 images per scenario (parking + traffic)
- **Recommended**: 5,000+ images for robust performance
- **Classes**: Car, Bike (motorcycle + bicycle), Truck, Bus
- **Split**: 70% train, 20% validation, 10% test

### Quality Requirements
- **Resolution**: Minimum 640x480, Preferred 1280x720+
- **Format**: JPG (for smaller file sizes)
- **Lighting**: Diverse conditions (day/night/twilight)
- **Weather**: Clear, overcast, rain (if safe)

---

## 📱 **Data Collection Scenarios**

### 1. **Parking Scenarios** (50% of dataset)

#### **Indoor Parking Garages**
- **Mall parking**: Multi-level garages with artificial lighting
- **Office buildings**: Corporate parking with varying occupancy
- **Residential complexes**: Apartment parking areas
- **Hospital parking**: High turnover, mixed vehicle types

**Key Variations**:
- Different floor levels (lighting variations)
- Entry/exit points (motion blur scenarios) 
- Peak vs off-peak hours (density variations)
- Pillar occlusions and tight spaces

#### **Outdoor Parking Lots**
- **Shopping centers**: Large surface lots with organized rows
- **Street parking**: Roadside parallel/angle parking
- **Market areas**: Chaotic parking with mixed vehicle types
- **Event venues**: Stadium, cinema, restaurant parking

**Key Variations**:
- Time of day (shadow changes)
- Seasonal variations (monsoon, summer, winter)
- Occupancy levels (empty to fully packed)
- Surface types (concrete, asphalt, gravel)

### 2. **Traffic Scenarios** (50% of dataset)

#### **Urban Roads**
- **City intersections**: Traffic lights, crosswalks
- **Main roads**: 2-4 lane roads with mixed traffic
- **Narrow streets**: Old city areas with close proximity
- **Commercial areas**: Heavy vehicle density

#### **Highway/Arterial Roads**
- **Highway stretches**: High-speed traffic
- **Toll plazas**: Queuing vehicles
- **Entry/exit ramps**: Merging traffic
- **Service roads**: Parallel traffic streams

**Indian Traffic Specifics**:
- **Mixed vehicle types**: Cars, bikes, buses, trucks, rickshaws
- **Lane discipline**: Vehicles in multiple lanes
- **High density**: Bumper-to-bumper traffic
- **Unique vehicles**: Auto-rickshaws, cycle-rickshaws

---

## 📷 **Camera Setup Guidelines**

### **Positioning**
- **Height**: 3-8 meters above ground (CCTV-like perspective)
- **Angle**: 30-60 degrees from horizontal (not directly overhead)
- **Coverage**: Capture 10-30 vehicles per frame typically
- **Stability**: Use tripod or stable mounting

### **Camera Settings**
- **Auto-focus**: Enable for varying distances
- **Auto-exposure**: Enable with exposure compensation if needed
- **ISO**: Keep below 1600 to minimize noise
- **White balance**: Auto or match lighting conditions

### **Technical Requirements**
- **Frame rate**: 15-30 FPS for video capture
- **Focus**: Ensure vehicles are clearly visible
- **Avoid**: Extreme backlighting, lens flares
- **Multiple angles**: Same scene from different positions

---

## 🎥 **Collection Methods**

### **Method 1: Static Camera Setup**
**Best for**: Parking lots, intersections, fixed monitoring points

**Process**:
1. Set up camera at optimal position
2. Record 10-30 minute sessions
3. Capture different times of day
4. Ensure variety in vehicle density
5. Extract frames every 2-3 seconds for annotation

### **Method 2: Mobile/Handheld Collection**
**Best for**: Diverse location coverage, quick data gathering

**Process**:
1. Use smartphone/camera with stabilization
2. Walk through parking areas slowly
3. Capture from multiple heights/angles
4. Focus on areas with good vehicle variety
5. Take both photos and short video clips

### **Method 3: Existing CCTV Footage**
**Best for**: Large-scale data collection (with permissions)

**Requirements**:
- Obtain proper permissions
- Ensure privacy compliance
- Check video quality/resolution
- Extract diverse time periods
- Verify ground truth accuracy

---

## 🏷️ **Annotation Guidelines**

### **YOLO Format Requirements**
Each image needs a corresponding `.txt` file with:
```
class_id center_x center_y width height
```
All values normalized (0.0 to 1.0)

### **Class Definitions**
```
0: car     - Cars, sedans, hatchbacks, SUVs, taxis
1: bike    - Motorcycles, scooters, bicycles  
2: truck   - Trucks, heavy vehicles, delivery vans
3: bus     - Buses, minibuses, large passenger vehicles
```

### **Bounding Box Guidelines**

#### **What to Include**
- ✅ Tight boxes around vehicle body
- ✅ Vehicles >50% visible
- ✅ Partially occluded vehicles
- ✅ Vehicles at image edges (if >30% visible)

#### **What to Exclude**
- ❌ Shadows separately
- ❌ Reflections in windows/mirrors
- ❌ Heavily occluded vehicles (<30% visible)
- ❌ Extremely distant vehicles (unclear details)

#### **Special Cases**
- **Motorcycles with riders**: Include rider in bbox
- **Trucks with trailers**: Single bbox for entire vehicle
- **Buses loading/unloading**: Include vehicle only, not passengers
- **Overlapping vehicles**: Separate bbox for each visible vehicle

---

## 🛠️ **Recommended Annotation Tools**

### **1. LabelImg (Free, Simple)**
```bash
pip install labelImg
labelImg
```
- Easy to use desktop application
- Direct YOLO format export
- Good for small to medium datasets
- Supports keyboard shortcuts

### **2. Roboflow (Web-based, Team Collaboration)**
- Professional annotation interface
- Built-in quality control
- Automatic augmentation options
- Export to multiple formats
- Team collaboration features

### **3. CVAT (Advanced, Open Source)**
```bash
git clone https://github.com/opencv/cvat
# Follow installation instructions
```
- Professional-grade annotation
- Video annotation support
- Multiple annotator workflow
- Advanced interpolation features

### **4. Label Studio (Enterprise Features)**
- ML-assisted annotation
- Active learning integration
- Custom annotation interfaces
- Integration with cloud storage

---

## 📊 **Quality Control Checklist**

### **Image Quality**
- [ ] Clear, well-lit images
- [ ] Minimal motion blur
- [ ] Good contrast between vehicles and background
- [ ] No extreme over/under exposure
- [ ] Resolution adequate for vehicle details

### **Annotation Quality**
- [ ] Consistent bounding box tightness
- [ ] Correct class assignments
- [ ] No missing vehicles >50% visible
- [ ] No duplicate annotations
- [ ] Proper handling of edge cases

### **Dataset Balance**
- [ ] Balanced class distribution (avoid bias)
- [ ] Diverse lighting conditions
- [ ] Various vehicle densities
- [ ] Different weather conditions
- [ ] Multiple camera angles/heights

---

## 🗂️ **Dataset Organization**

### **Directory Structure**
```
dataset/
├── raw_collection/
│   ├── parking_indoor/
│   ├── parking_outdoor/
│   ├── traffic_urban/
│   └── traffic_highway/
├── processed/
│   ├── images/
│   │   ├── train/
│   │   ├── val/
│   │   └── test/
│   └── labels/
│       ├── train/
│       ├── val/
│       └── test/
└── metadata/
    ├── collection_log.csv
    ├── annotation_stats.json
    └── quality_report.md
```

### **Metadata Tracking**
For each image, maintain:
- Collection date/time
- Location type (parking/traffic)
- Weather conditions
- Camera settings
- Annotation quality score
- Number of vehicles per class

---

## 📈 **Collection Schedule & Milestones**

### **Phase 1: Initial Collection (Week 1-2)**
- [ ] 500 parking images (indoor/outdoor mixed)
- [ ] 500 traffic images (urban/highway mixed)
- [ ] Set up annotation workflow
- [ ] Train initial annotators

### **Phase 2: Diverse Expansion (Week 3-4)**
- [ ] 1,500 additional images (3,000 total)
- [ ] Focus on weather/lighting diversity
- [ ] Include challenging scenarios
- [ ] Quality control reviews

### **Phase 3: Augmentation & Validation (Week 5)**
- [ ] Run augmentation pipeline (4x expansion)
- [ ] Final quality checks
- [ ] Create train/val/test splits
- [ ] Dataset statistics report

---

## 🎯 **Success Metrics**

### **Quantitative Targets**
- **Total annotated images**: 5,000+ (before augmentation)
- **Class distribution**: 40% cars, 35% bikes, 15% trucks, 10% buses
- **Scenario split**: 50% parking, 50% traffic
- **Quality score**: >95% correct annotations (manual review)

### **Diversity Targets**
- **Lighting conditions**: 60% day, 25% twilight, 15% night
- **Weather**: 70% clear, 20% overcast, 10% rain
- **Vehicle density**: 30% low, 50% medium, 20% high
- **Locations**: 10+ different locations per scenario type

---

## 🚀 **Getting Started**

### **Day 1: Setup**
1. Install annotation tool (LabelImg recommended for start)
2. Create dataset directory structure
3. Identify 3-5 initial collection locations
4. Test camera setup and settings

### **Day 2-3: Initial Collection**
1. Collect 100-200 images from each scenario
2. Practice annotation on 20-30 images
3. Establish annotation guidelines
4. Create quality control process

### **Week 1: Production Collection**
1. Scale up to target collection rate
2. Implement quality reviews
3. Track progress against targets
4. Refine collection strategy based on initial results

---

## 🛡️ **Legal & Privacy Considerations**

### **Public Spaces**
- Generally acceptable to photograph in public areas
- Avoid focusing on license plates/personal details
- Consider local regulations and guidelines

### **Private Property**
- Obtain explicit permission before collecting
- Respect posted photography policies
- Consider privacy of vehicle owners

### **Data Storage**
- Secure storage of collected images
- Regular backups of annotation work
- Consider data retention policies

---

## 📞 **Support & Resources**

### **Annotation Support**
- YOLO format validation scripts
- Automated quality check tools
- Annotation statistics generation
- Progress tracking dashboards

### **Technical Support**
- Camera setup guidelines
- Lighting optimization tips
- Storage and backup solutions
- Annotation tool troubleshooting

---

**Remember**: High-quality, diverse training data is the foundation of robust vehicle detection. Invest time in proper collection and annotation for the best results!