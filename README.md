# PolyText Annotator

A simple, zero-dependency polygon annotation tool for Kannada signboard and milestone photos.

## Quick Start

Double-click `start.bat` (or run `.\start.bat`). It starts the server and opens **http://127.0.0.1:8000/** in your browser.

## Core Workflow

1. **Load images in bulk:** Click **Add Images**, **Folder**, or drag and drop images/folders onto the canvas.
2. **Import to continue anytime:** Click **Import Label.txt** to load an existing `Label.txt` and keep annotating. Progress (images, polygons, labels, done marks) also auto-saves in IndexedDB in your browser.
3. **Locked polygons by default:** Every polygon locks automatically as soon as it is drawn or imported. Clicking or dragging near/inside locked polygons will never disturb them, so you can draw tightly spaced lines cleanly.
4. **Edit only when you click Edit:** Click **Edit** on a polygon card in the sidebar to unlock that single polygon. Drag corners to adjust, click an edge **+** dot to add a corner, or right-click a corner to remove it (when 5+ corners). Click **Lock** (or press `Esc`) to lock it again.
5. **Export validated UTF-8 `Label.txt`:** Set **Path prefix** (default `images/`), then click **Export Label.txt**.

## Output Format (`Label.txt`)

```text
images/IMG_0001.jpg	[{"transcription":"ಮೈಸೂರು","points":[[69,327],[708,327],[708,539],[69,506]],"illegibility":false},{"transcription":"Mysuru","points":[[67,524],[650,524],[650,671],[67,671]],"illegibility":false}]
images/IMG_0003.jpg	[{"transcription":"###","points":[[10,12],[45,12],[45,25],[10,25]],"illegibility":true}]
```

Export guarantees:
- **Tab separator (`\t`):** Exactly one actual tab between the path and `[`.
- **Exact path match:** Uses your configured path prefix (default `images/`) + filename.
- **One line per image:** Compact single-line JSON array with tabs/newlines stripped from text.
- **Clockwise quads:** 4-point polygons are automatically ordered `TL → TR → BR → BL` on export.
- **Illegible parity:** Always enforces `"transcription":"###"` together with `"illegibility":true`.
- **UTF-8 encoding:** Saved as UTF-8 without BOM, LF line endings, NFC-normalized Kannada text.

## Optional Validation Script

Verify any exported `Label.txt` with Python stdlib (no installs needed):

```powershell
python scripts/validate_label.py Label.txt
python scripts/validate_label.py Label.txt --prefix images/ --metadata PhD_Dataset_Metadata.csv
```

## Project Structure

```text
polytext-annotator/
├── index.html
├── README.md
├── css/
│   ├── variables.css
│   ├── layout.css
│   └── components.css
├── js/
│   ├── config.js       # Constants & polygon colors
│   ├── storage.js      # IndexedDB auto-save (images + annotations)
│   ├── state.js        # State, lock/edit index, undo/redo
│   ├── geometry.js     # Coordinate transforms & hit-testing
│   ├── canvas.js       # Locked-by-default canvas & single-polygon edit mode
│   ├── io.js           # Bulk image loading & strict UTF-8 Label.txt I/O
│   ├── ui.js           # Queue, polygon cards with Edit/Lock, status bar
│   └── app.js          # App wiring & keyboard shortcuts
└── scripts/
    └── validate_label.py
```
