// DOM references and editor state.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// DOM refs
// ─────────────────────────────────────────────────────────────────────────────

const $ = (id) => document.getElementById(id);
const els = {
  fileInput:    $("file-input"),
  openLibBtn:   $("open-library-btn"),
  imgStat:      $("img-stat"),
  rotateBtn:    $("rotate-btn"),
  flipHBtn:     $("flip-h-btn"),
  flipVBtn:     $("flip-v-btn"),

  mergeMode:    $("merge-mode"),
  mergeHint:    $("merge-hint"),
  merge5050Row: $("merge-5050-row"),
  mergeSlotA:   $("merge-slot-a"),
  mergeSlotB:   $("merge-slot-b"),
  mergeSlotC:   $("merge-slot-c"),
  mergeSlotD:   $("merge-slot-d"),
  mergeInputA:  $("merge-input-a"),
  mergeInputB:  $("merge-input-b"),
  mergeInputC:  $("merge-input-c"),
  mergeInputD:  $("merge-input-d"),
  mergeLibA:    $("merge-lib-a"),
  mergeLibB:    $("merge-lib-b"),
  mergeLibC:    $("merge-lib-c"),
  mergeLibD:    $("merge-lib-d"),
  mergeAStat:   $("merge-a-stat"),
  mergeBStat:   $("merge-b-stat"),
  mergeCStat:   $("merge-c-stat"),
  mergeDStat:   $("merge-d-stat"),
  merge5050:    $("merge-5050"),
  mergeGo:      $("merge-go"),

  toolBtns:        document.querySelectorAll(".tool-btn"),
  activeToolLabel: $("active-tool-label"),
  toolOptionGroups: document.querySelectorAll(".tool-options-group"),
  threshold:    $("threshold"),
  thresholdVal: $("threshold-val"),
  aiMode:       $("ai-mode"),
  aiThreshold:  $("ai-threshold"),
  aiThresholdVal: $("ai-threshold-val"),
  aiInvert:     $("ai-invert"),
  aiRunBtn:     $("ai-run-btn"),
  aiStat:       $("ai-stat"),
  brushSize:    $("brush-size"),
  brushSizeVal: $("brush-size-val"),
  brushHardness:    $("brush-hardness"),
  brushHardnessVal: $("brush-hardness-val"),
  patternType:    $("pattern-type"),
  patternScale:   $("pattern-scale"),
  patternScaleVal:$("pattern-scale-val"),
  patternDensity: $("pattern-density"),
  patternDensityVal: $("pattern-density-val"),
  patternAngle:   $("pattern-angle"),
  patternAngleVal: $("pattern-angle-val"),
  brushShapeRow:    $("brush-shape-row"),
  brushCursor:      $("brush-cursor"),
  feather:      $("feather"),
  history:      $("history"),
  undoBtn:      $("undo-btn"),
  redoBtn:      $("redo-btn"),
  resetEdits:   $("reset-edits-btn"),

  maxSize:      $("max-size"),
  saveBtn:      $("save-btn"),
  saveLibBtn:   $("save-library-btn"),
  libDialog:    $("lib-dialog"),
  libDialogGrid:  $("lib-dialog-grid"),
  libDialogClose: $("lib-dialog-close"),

  applyBtns:    document.querySelectorAll(".apply-screen"),
  splitBtns:    document.querySelectorAll(".split-btn"),
  splitPreview: $("split-preview"),
  glowPreview:  $("glow-preview"),
  cropConfirm:  $("crop-confirm-btn"),
  cropCancel:   $("crop-cancel-btn"),
  wallLayout:   $("wall-layout"),
  wallCanvas:   $("wall-canvas"),
  wallApply:    $("wall-apply"),
  wallStagedHint: $("wall-staged-hint"),
  wallClear:    $("wall-clear"),
  wallResetPos: $("wall-reset-pos"),
  wallStat:     $("wall-stat"),

  canvasArea:   $("canvas-scroll"),
  canvasHost:   $("canvas-host"),
  canvas:       $("canvas"),
  placeholder:  $("placeholder"),
  selectionRect:$("selection-rect"),
  activeRegion: $("active-region"),
  splitLine:    $("split-line"),
  canvasStat:   $("canvas-stat"),
  canvasApplyBtn: $("canvas-apply-btn"),

  shapeOverlay: $("shape-overlay"),
  shapeToolbar: $("shape-toolbar"),
  shapeLabel:   $("shape-toolbar-label"),
  shapeConfirm: $("shape-confirm"),
  shapeCancel:  $("shape-cancel"),

  zoomOut:      $("zoom-out"),
  zoomIn:       $("zoom-in"),
  zoomFit:      $("zoom-fit"),
  zoom100:      $("zoom-100"),
  zoomDisplay:  $("zoom-display"),

  toast:        $("toast"),
};
const ctx = els.canvas.getContext("2d", { willReadFrequently: true });

// ─────────────────────────────────────────────────────────────────────────────
// State
//
// originalData is the pristine (rotated, if user rotated) ImageData of the
// loaded image. clicks is the ordered list of committed edits to apply on
// top; each entry is one of:
//   { kind: "color",   r, g, b, threshold }
//   { kind: "region",  x0, y0, x1, y1 }
//   { kind: "polygon", points: [{x,y}, ...] }
//   { kind: "ellipse", cx, cy, rx, ry }
// All coords are CANVAS pixels.
//
// editingShape is the in-progress polygon/ellipse the user is drawing
// before confirming. Same schema as clicks entries. Rendered as an SVG
// overlay with draggable handles; committed to clicks on Confirm.
//
// applyMask() rebuilds the displayed canvas from originalData + clicks +
// feather flag, never mutating originalData. Undo and threshold changes
// stay non-destructive.
// ─────────────────────────────────────────────────────────────────────────────

let originalData = null;
let clicks = [];
let sourceName = "wallpaper";
let zoom = 1.0;       // CSS scaling factor on the canvas element
let currentTool = "color";
let editingShape = null;
let shapeDrag = null; // { type: "corner", idx } | { type: "ellipse-handle", pos } | { type: "ellipse-draw", anchor: {x, y} }

// For the "Click in region" tool: the active bounded rectangle
// (canvas-px coords) persists across clicks until the user drags a new
// one or switches tool. New color clicks made in this tool get the
// region attached so applyMask restricts the colour match to it.
let boundedRegion = null;
let boundedAnchor = null;  // mousedown anchor for drag-vs-click distinction
let boundedDragging = false;

// For the "Restore brush" tool: an in-progress stroke is a list of
// stamps recorded along the drag path. On mouseup the stroke gets
// committed to clicks as a single restore entry; applyMask paints
// originalData's alpha back over any pixel inside any stamp, faded by
// the per-stamp hardness ramp.
let brushStroke = null;
let brushShape = "round";  // "round" | "square"

// Redo stack — populated by undo, cleared by any new edit. updateHistory()
// reflects emptiness in els.redoBtn.disabled.
let redoStack = [];

// Tool label shown above the options panel; kept in sync with currentTool.
// Each tool label is looked up via t("tool.<key>.name") so switching
// languages re-renders the active-tool header in selectTool().
const TOOL_KEYS = {
  color:    "tool.color.name",
  bounded:  "tool.bounded.name",
  region:   "tool.region.name",
  polygon:  "tool.polygon.name",
  ellipse:  "tool.ellipse.name",
  restore:  "tool.restore.name",
  erase:    "tool.erase.name",
  pattern:  "tool.pattern.name",
  crop:     "tool.crop.name",
  ai:       "tool.ai.name",
};
