# PartDraft for FreeCAD

PartDraft tapers selected faces of a Part solid directly with Open CASCADE. The feature stays editable in the model tree and computes its shape without a Body or temporary document. When drafting a planar face next to a supported cylindrical fillet, it rebuilds the fillet at its original radius.

## Installation

Tested with FreeCAD 1.1.4 on Windows. The geometry code uses the PythonOCC bindings available in that installation.

1. In FreeCAD's Python console, run `App.getUserAppDataDir()` to locate your FreeCAD user directory.
2. Clone or extract this repository into a subfolder of `Mod` in that directory. Place `InitGui.py` directly inside the subfolder alongside both Python modules and the SVG.
3. Restart FreeCAD. In **Tools → Customize → Toolbars**, choose the **Part** workbench and add **PartDraft** to a toolbar. The command ID is `Part_Draft`.

## Use

Open **PartDraft**, select the faces of one solid, and click **Confirm Selection** to preview. Set the angle, neutral plane, and pull direction as needed, then click **OK**. Double-click the feature to edit it. To remove a face from the draft, highlight its entry in the dialog's face list and press **Delete**.

The icon is adapted from FreeCAD's PartDesign Draft icon. The source SVG retains its original credits and license information.
