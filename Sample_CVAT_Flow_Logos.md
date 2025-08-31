# Sample CVAT Flow — High-Accuracy Logo Detection & Classification

This guide explains how to use this CVAT-based application to curate data, annotate, train, evaluate, and iterate on models that detect and classify logos. The process targets 90%+ accuracy for the specific logos in your broadcast/stadium imagery.

Use this as a template for the sample image provided and scale to full datasets (videos, frames, stills).

---

## 0) Prerequisites

- Backend and UI running (see `README.dev.md`).
- A superuser exists and you can log in.
- Python 3.9+ on your training machine.
- Recommended training stack: Ultralytics YOLO (v8 or newer) for single-stage multi-class detection. Optionally add a second-stage classifier for fine-grained logo variants.

```bash
pip install --upgrade ultralytics==8.3.0

# or for the latest
python -m pip install --upgrade ultralytics
```

Optional (but helpful): Git LFS or DVC for dataset versioning.

---

## 1) Define the Objective and Label Taxonomy

- Goal: Detect and classify stadium/broadcast logos at various scales, angles, lighting, motion blur, and occlusions.
- Logos in the provided sample frame (verify exact canonical class names before annotation):
  - `seatgeek`
  - `blue_california`
  - `security_benefit`
  - `arco`
  - `dodgers_la_logo` (infield grass/mound)
  - Add any other visible sponsors you care about.

Guidelines:
- Keep class names lowercase with underscores.
- Each signboard instance is one object if text + icon are inseparable (e.g., the "ARCO" word with diamond mark counts as a single `arco` object).
- If a board displays multiple unrelated brands, annotate each as a separate object.
- Add attributes (per shape/track) to help training/QA:
  - `occluded: true|false`
  - `blurred: true|false`
  - `truncated: true|false`
  - `lighting: daylight|night|mixed`

Target data volume for 90%+: Aim for 300–1,000 instances per class covering different scales, angles, and lighting. Include 10–30% hard negatives (sign-like regions with no target logo).

---

## 2) Create a Project and Labels (CVAT UI)

1. In CVAT UI, go to Projects → Create project → Name: `logos-stadium-detection`.
2. Add labels matching your taxonomy (see above). For each label, add attributes `occluded`, `blurred`, `truncated` (boolean) and `lighting` (enum).
3. Save the project.

Tips:
- You can export/import label sets between projects from CVAT for re-use.

---

## 3) Create a Task and Ingest Data

1. Go to Tasks → Create new task.
2. Attach to the `logos-stadium-detection` project.
3. Upload data:
   - Single images (e.g., the provided frame) or
   - Videos: CVAT will sample frames automatically (configure frame step; default `1`).
4. Click Create. CVAT will process and index the data.

Recommended:
- For video labeling, use a frame step of 2–5 for the first pass, then backfill hard frames.
- Keep tasks small (e.g., 1–5 videos or 100–500 frames) to speed up review cycles.

---

## 4) Annotation Workflow and Quality Control

1. Open the task → Jobs → Start labeling.
2. Use Rectangle tool (bounding boxes) for all logos. Prefer boxes unless a logo is extremely non-rectangular; polygons are optional.
3. Tight boxes: include the entire printed logo; avoid excessive empty background.
4. Occlusions/Truncation: still annotate if >50% visible. Set attributes accordingly.
5. Duplicated instances: annotate each visible instance separately.
6. For video, create Tracks for moving logos (e.g., camera pans). Adjust keyframes; let CVAT interpolate.
7. Use Review mode for QA. A second reviewer should verify labels and attributes.

Acceptance criteria for 90%+ targets:
- Inter-annotator agreement > 0.95 IoU on boxes.
- Attribute completeness > 98% for occluded/blurred/truncated.
- Zero class-name typos (use label list only).

Shortcuts: Open the Hotkeys panel in CVAT and learn navigation, create box, next frame, switch label.

---

## 5) (Optional) Model-Assisted Labeling (MAL)

If you have a baseline detector, you can:
- Run inference offline and import predictions (COCO/YOLO) as annotations for review/correction.
- Or integrate a serverless model with CVAT to pre-label frames (see `serverless/` and CVAT docs). This speeds up labeling and yields more data faster.

---

## 6) Export from CVAT

After QA, export the dataset.

- Recommended formats: `COCO 1.0` or `YOLO (Ultralytics)`.
- Keep splits consistent: train/val/test = 80/10/10. If exporting a single split, manually reorganize later.

Example export structure (YOLO):
```
logos_dataset/
  images/
    train/
    val/
    test/
  labels/
    train/
    val/
    test/
```

Create a dataset definition file for YOLO (e.g., `logos.yaml`):
```yaml
path: ./logos_dataset
train: images/train
val: images/val
test: images/test
names:
  0: seatgeek
  1: blue_california
  2: security_benefit
  3: arco
  4: dodgers_la_logo
```

---

## 7) Train a Detector (Ultralytics YOLO)

Baseline single-stage multi-class detector:
```bash
# Example: medium model, adjust imgsz/batch/epochs to your GPU
yolo detect train \
  model=yolov8m.pt \
  data=logos.yaml \
  imgsz=1280 \
  epochs=100 \
  batch=16 \
  mosaic=1.0 \
  hsv_h=0.015 hsv_s=0.7 hsv_v=0.4 \
  degrees=5 translate=0.1 scale=0.5 shear=2 \
  fliplr=0.5 \
  workers=8 device=0 \
  project=runs/logos \
  name=yolov8m-logos
```

Notes for high accuracy:
- Use larger imgsz (960–1536) and stronger augmentations for far logos.
- Auto-anchors are handled automatically.
- If classes are imbalanced, use class weights or oversample rare classes.
- Train until val mAP50-95 plateaus; use early stopping.
- Keep a fixed validation set for fair comparison across experiments.

Two-stage option (often boosts accuracy on visually similar brands):
1. Stage 1: Train a single-class detector `logo_any` to find logos.
2. Stage 2: Crop detections and train a classifier on crops:
   ```bash
   yolo classify train model=resnet50 data=logo_crops/ epochs=50 imgsz=224
   ```
3. During inference: detect → crop → classify per crop.

---

## 8) Evaluate and Hit 90%+

Validation on the held-out test split:
```bash
yolo detect val \
  model=runs/logos/yolov8m-logos/weights/best.pt \
  data=logos.yaml \
  imgsz=1280
```

Track these metrics:
- mAP50 and mAP50-95 per class.
- Precision/Recall/F1. Tune confidence/NMS thresholds to maximize F1.
- Confusion matrix to spot confusable brands.

Acceptance checklist:
- Each critical class achieves ≥90% precision and ≥90% recall on test split, or overall mAP50 ≥ 0.90.
- False positives on hard negatives are minimal.

---

## 9) Iterate with Active Learning

- Run inference on new, unlabeled games/frames.
- Sort predictions by low confidence or high loss regions; re-import those frames to CVAT.
- Label hard cases (extreme scales, motion blur, angled signs, partial occlusion).
- Re-train and re-evaluate. Maintain a changelog of experiments.

---

## 10) Deploy Back to CVAT (Optional)

You can register your trained detector to accelerate future labeling:
- Convert/export weights as needed (PyTorch/ONNX/OpenVINO).
- Use CVAT serverless integration (see `serverless/`) to expose a REST endpoint.
- In CVAT UI, register the model under Models/Integrations, then use Auto Annotation inside a task/job.

---

## 11) Inference on New Media (Standalone)

```bash
yolo detect predict \
  model=runs/logos/yolov8m-logos/weights/best.pt \
  source=/path/to/images_or_video \
  imgsz=1280 \
  conf=0.25 save=True
```

Inspect results, adjust thresholds, and update your dataset with mistakes.

---

## 12) Data and Experiment Management

- Store raw data, annotations, and exports under version control (Git LFS or DVC).
- Keep `logos.yaml` and an `EXPERIMENTS.md` with hyperparameters, metrics, and findings.
- Freeze a test set and do not touch it between experiments.

---

## Appendix A — Annotation Policy Details

- Bounding box should include all visible parts of the logo; avoid >10% background padding.
- Consider a `tiny_logo` tag for objects occupying <0.05% of the frame; curate special crops for these.
- Treat mirrored logos as the same class unless the brand has official left/right variants.
- For digital LED boards that animate, ensure multiple frames across different states.

---

## Appendix B — Common Pitfalls

- Training on only a few frames → poor generalization. Diversify games, camera angles, zoom levels.
- Missing hard negatives → many false positives on generic text/graphics.
- Overfitting to one stadium → add more venues/broadcasts if the deployment domain is broader.
- Inconsistent label names → enforce a label map and validate before export.

---

## Appendix C — Reproducible Baseline Command Summary

```bash
# 1) Export YOLO from CVAT → logos_dataset/
# 2) Define dataset file logos.yaml (paths and names)
# 3) Train
yolo detect train model=yolov8m.pt data=logos.yaml imgsz=1280 epochs=100 batch=16 project=runs/logos name=yolov8m-logos
# 4) Validate
yolo detect val   model=runs/logos/yolov8m-logos/weights/best.pt data=logos.yaml imgsz=1280
# 5) Predict on new media
yolo detect predict model=runs/logos/yolov8m-logos/weights/best.pt source=/path/to/media imgsz=1280 conf=0.25 save=True
```

With careful taxonomy, consistent annotation, and iterative hard-negative mining, achieving ≥90% precision/recall per class is realistic for clearly visible stadium logos.
