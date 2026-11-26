# PartDraft for FreeCAD

PartDraft tapers one or more faces of a solid. It creates an editable **PartDraft** feature in the Part workbench and calculates the shape directly with Open CASCADE. A Part Design Body is optional.

## Install

1. Download the **PartDraft ZIP** attached to the [latest release](https://github.com/szzer/Draft-in-part-workbench-FreeCAD/releases/latest).
2. In FreeCAD’s Python console, run `App.getUserAppDataDir()` to find your user directory. Close FreeCAD and extract the ZIP into **Mod** inside that directory. You should have `Mod/PartDraft/InitGui.py`, with the Python modules and SVG beside it. If upgrading an existing installation, replace the contents of that add-on folder so only one copy loads.
3. Restart FreeCAD and activate the **Part** workbench. In **Tools → Customize → Toolbars**, choose the Part workbench and add **PartDraft** to a toolbar. The command ID is `Part_Draft`.

Tested on FreeCAD 1.1.4 for Windows using its bundled PythonOCC bindings.

## Make your first draft

1. Open a document containing a solid. Click **PartDraft** with nothing selected, then click the faces you want to taper. You can also select faces before launching the command.
2. Click **Confirm Selection** to preview. Set **Draft angle**. If FreeCAD cannot infer the direction you want, click **Neutral Plane** and pick a planar face, then click **Pull Direction** and pick a straight edge.
3. Check the preview and click **OK**. To edit the result later, double-click **PartDraft** in the model tree. Expand it to find its source and reference objects.

![Draft Parameters immediately after launching with no selection; the face list is empty and the prompt asks for faces on one solid.](docs/images/dialog-start.png)

## Pick and review faces

| Control or gesture | What it does |
|---|---|
| **Confirm Selection / Select Faces** | In selection mode the source solid is visible. **Confirm Selection** computes the preview. The same button then reads **Select Faces** and returns to the source so you can revise the list. |
| **Box Select Faces** | Click the button, then drag a rectangle in the 3D view. It adds faces from the source solid and skips duplicates. The box can include faces behind the visible surface. |
| **Face list** | Each row is a source face included in the draft. Click a row to highlight that face in amber on the model. Ctrl-click rows individually or Shift-click a range to highlight several. Double-click a row to preview. |
| **Remove faces** | In the 3D view, Ctrl+left-click an included face to remove it. In the list, highlight one or more rows and press **Delete**, or right-click and choose **Remove selected faces**. Keep keyboard focus in the list when using Delete. Removing an entry edits the draft selection. |
| **Status message** | The text below the controls prompts for a selection or explains why a preview failed. Adjust the faces, references, or angle and confirm again. |

| Selected row in the dialog | Corresponding face in the 3D view |
|---|---|
| ![Face1 highlighted in the face list; Face3 is also included in the draft.](docs/images/dialog-faces.png) | ![The flat side of a filleted box highlighted in amber.](docs/images/selected-face.png) |

## Set the angle and references

| Control | How to use it |
|---|---|
| **Draft angle** | Enter the taper in degrees or use the spin arrows. The default is 1.5°. Changes update the shape while preview is active. |
| **Neutral Plane** | Click the button and pick the plane about which the faces taper. A planar face or datum plane works. To use a straight edge as the neutral reference, first specify a perpendicular pull direction. Leave the field empty to infer a plane from the first working face. |
| **Pull Direction** | Click the button and pick a straight edge or datum line that defines the pull axis. When empty, PartDraft uses the neutral plane’s normal. |
| **Reference fields** | The read-only boxes beside the two buttons show the selected object and subelement, such as `Fillet.Face5`. Pick again to replace a reference, or right-click its field and choose **Clear reference** to return to automatic selection. |
| **Reverse pull direction** | Switches the sign of the draft about the same neutral plane. Use the preview to check which way the wall slopes. |
| **OK / Cancel** | **OK** recomputes and commits the feature. **Cancel** discards the current creation or edit, including changes shown in preview. |

### Example: draft a wall beside a fillet

The example below starts with a 10 mm box and a 2 mm cylindrical edge fillet. The selected faces are a planar wall (`Face1`) and the adjacent round (`Face3`). The bottom face supplies the neutral plane and a vertical edge supplies the pull direction. At **5°**, the preview is one valid solid; the round retains its **2 mm** radius. Face and edge numbers are specific to this example.

| Preview settings | Result in the 3D view |
|---|---|
| ![Preview mode showing Select Faces, the 5 degree angle, Fillet.Face5 as the neutral plane, Box.Edge1 as pull direction, and the reverse checkbox.](docs/images/dialog-preview.png) | ![Preview of the tapered box with its rounded corner.](docs/images/draft-preview.png) |

PartDraft can preserve a cylindrical fillet tangent to two planar supports. If you select only that fillet, the command tapers both supports and rebuilds the round. If you also select a support, your explicit wall selection takes precedence. For a complex blend that cannot be rebuilt, try a smaller angle or a different face and neutral plane.

The icon is adapted from FreeCAD’s PartDesign Draft icon. The SVG retains its original credits and license information.
