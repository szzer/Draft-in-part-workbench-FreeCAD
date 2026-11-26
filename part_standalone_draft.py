"""Provide the Part workbench command, task dialog, and model-tree entry for Draft.

The command opens the dialog to create or edit a draft. The dialog collects
the faces, neutral plane, pull direction, angle, and reverse setting. Preview
and OK apply those choices to the feature. PartDraft from part_direct_draft.py computes
the shape directly with Open CASCADE. DraftTree supplies the icon,
nests the source and reference objects, and handles double-click editing."""

from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from part_direct_draft import PartDraft

DRAFT_ICON = str(Path(__file__).with_name("Part_Draft.svg"))


class DraftFaceList(QtWidgets.QListWidget):
    """Claim Delete before Qt dispatches the model tree's document-wide shortcut."""
    removeRequested = QtCore.Signal()

    def event(self, event):
        kind = event.type()
        if (kind in (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress)
                and event.key() == QtCore.Qt.Key_Delete
                and event.modifiers() == QtCore.Qt.NoModifier):
            event.accept()
            if kind == QtCore.QEvent.KeyPress and not event.isAutoRepeat():
                self.removeRequested.emit()
            return True
        return super().event(event)



class DraftPanel:
    """Select faces and references, preview the result, and commit or cancel the draft."""

    def __init__(self, feature, base, faces):
        self.feature = feature
        self.doc = feature.Document
        self.base = base
        self.old_visibility = base.ViewObject.Visibility if base is not None else None
        self.refs = {prop: getattr(feature, prop) for prop in ("NeutralPlane", "PullDirection")}
        self.buttons = {}
        self.fields = {}
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Draft Parameters")
        layout = QtWidgets.QVBoxLayout(self.form)

        self.buttons["faces"] = self.pick_button("Confirm Selection", "faces")
        self.buttons["faces"].setToolTip("Toggle between selecting faces and previewing the draft")
        layout.addWidget(self.buttons["faces"])
        self.face_list = DraftFaceList()
        self.face_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.face_list.addItems(faces)
        self.face_list.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        remove = self.face_list.addAction("Remove selected faces")
        self.face_list.removeRequested.connect(self.remove_faces)
        remove.triggered.connect(self.remove_faces)
        self.face_list.itemClicked.connect(self.highlight)
        self.face_list.itemDoubleClicked.connect(lambda *_: self.preview())
        layout.addWidget(self.face_list)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Draft angle"))
        self.angle = Gui.UiLoader().createWidget("Gui::QuantitySpinBox")
        self.angle.setProperty("unit", "deg")
        self.angle.setProperty("minimum", -90.0)
        self.angle.setProperty("maximum", 89.9999999999427)
        self.angle.setProperty("rawValue", feature.Angle.Value)
        row.addWidget(self.angle, 1)
        layout.addLayout(row)

        for prop, title in (("NeutralPlane", "Neutral Plane"), ("PullDirection", "Pull Direction")):
            row = QtWidgets.QHBoxLayout()
            self.buttons[prop] = self.pick_button(title, prop)
            row.addWidget(self.buttons[prop])
            field = QtWidgets.QLineEdit()
            field.setReadOnly(True)
            field.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
            clear = field.addAction("Clear reference")
            clear.triggered.connect(lambda checked=False, p=prop: self.set_reference(p, None))
            self.fields[prop] = field
            self.show_reference(prop)
            row.addWidget(field, 1)
            layout.addLayout(row)

        self.reverse = QtWidgets.QCheckBox("Reverse pull direction")
        self.reverse.setChecked(feature.Reversed)
        layout.addWidget(self.reverse)
        self.status = QtWidgets.QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.set_mode("faces")
        QtCore.QObject.connect(self.angle, QtCore.SIGNAL("valueChanged(double)"), self.update_preview)
        self.reverse.toggled.connect(self.update_preview)
        self.observing = True
        Gui.Selection.addObserver(self)
        self.form.destroyed.connect(self.detach)
        if self.face_list.count():
            self.preview()

    def pick_button(self, text, mode):
        button = QtWidgets.QToolButton()
        button.setText(text)
        button.setCheckable(True)
        button.clicked.connect(lambda checked: self.set_mode(mode) if checked else self.preview())
        return button

    def set_mode(self, mode):
        self.mode = mode
        for key, button in self.buttons.items():
            button.setChecked(key == mode)
        self.buttons["faces"].setText("Confirm Selection" if mode == "faces" else "Select Faces")
        if mode != "preview":
            self.feature.ViewObject.hide()
            if self.base is not None:
                self.base.ViewObject.show()
        self.message("Select faces on one solid." if mode == "faces" and not self.face_list.count() else "")

    def message(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def addSelection(self, doc_name, obj_name, sub, point):
        # FreeCAD delivers one viewport pick at a time to the active picker.
        if doc_name != self.doc.Name or self.mode == "preview":
            return
        source = self.doc.getObject(obj_name)
        if source is None or source == self.feature or self.feature in source.OutListRecursive:
            return
        if self.mode != "faces":
            self.set_reference(self.mode, (source, [sub] if sub else []))
            return
        if not sub.startswith("Face") or not source.isDerivedFrom("Part::Feature") or not source.Shape.Solids:
            self.message("Select a face on a solid.")
            return
        if self.base is None:
            self.base = source
            self.old_visibility = source.ViewObject.Visibility
        if source != self.base:
            self.message("Select faces on " + self.base.Label + ".")
            return
        if not self.face_list.findItems(sub, QtCore.Qt.MatchExactly):
            self.face_list.addItem(sub)
        self.status.hide()

    def highlight(self, item):
        if self.base is not None:
            self.set_mode("faces")
            Gui.Selection.setPreselection(self.doc.Name, self.base.Name, item.text())

    def remove_faces(self):
        self.set_mode("faces")
        for item in self.face_list.selectedItems():
            self.face_list.takeItem(self.face_list.row(item))

    def show_reference(self, prop):
        ref = self.refs[prop]
        self.fields[prop].setText(".".join([ref[0].Label] + list(ref[1])) if ref else "")

    def set_reference(self, prop, ref):
        self.refs[prop] = ref
        self.show_reference(prop)
        if self.face_list.count():
            self.preview()
        else:
            self.set_mode("faces")

    def update_preview(self, *args):
        if self.mode == "preview":
            self.preview()

    def preview(self):
        try:
            self.apply()
        except Exception as error:
            self.set_mode("faces")
            self.message(str(error))
            return
        self.set_mode("preview")

    def detach(self, *args):
        if self.observing:
            Gui.Selection.removeObserver(self)
            self.observing = False

    def apply(self):
        faces = [self.face_list.item(i).text() for i in range(self.face_list.count())]
        if not faces:
            raise ValueError("Select at least one face to draft.")
        f = self.feature
        f.Base = (self.base, faces)
        f.NeutralPlane = self.refs["NeutralPlane"]
        f.PullDirection = self.refs["PullDirection"]
        f.Angle = self.angle.property("rawValue")
        f.Reversed = self.reverse.isChecked()
        # Rebuild from the dialog values before showing the result.
        self.doc.recompute()
        if not f.isValid() or f.Shape.isNull():
            raise ValueError(f.getStatusString())
        self.base.ViewObject.hide()
        f.ViewObject.show()

    def accept(self):
        try:
            self.apply()
        except Exception as error:
            self.message(str(error))
            return False
        # Keep the accepted changes together as one undoable operation.
        self.detach()
        self.doc.commitTransaction()
        Gui.Control.closeDialog()
        return True

    def reject(self):
        # Cancel also rolls back any previews applied during this edit.
        self.detach()
        self.doc.abortTransaction()
        if self.base is not None:
            self.base.ViewObject.Visibility = self.old_visibility
        self.doc.recompute()
        Gui.Control.closeDialog()
        return True

    # Allow picking geometry and rotating the model while the task panel is open.
    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True


# FreeCAD calls this view provider to draw the tree entry and open the editor.
class DraftTree:
    def getIcon(self):
        # Share the Part-blue artwork with the toolbar command.
        return DRAFT_ICON

    def __init__(self, view):
        view.Proxy = self

    def attach(self, view):
        self.feature = view.Object

    def claimChildren(self):
        base = self.feature.Base
        # Nest the source and any distinct reference objects under this Draft in the tree.
        children = [base[0]] if base else []
        for ref in (self.feature.NeutralPlane, self.feature.PullDirection):
            if ref and ref[0] not in children:
                children.append(ref[0])
        return children

    def doubleClicked(self, view):
        if Gui.Control.activeDialog() or not view.Object.Base:
            return False
        feature = view.Object
        base, faces = feature.Base
        feature.Document.openTransaction("Edit Part Draft")
        try:
            Gui.Control.showDialog(DraftPanel(feature, base, faces))
        except Exception:
            feature.Document.abortTransaction()
            raise
        return True

    # The document stores the feature properties. On reopening, attach() reconnects this view to the feature.
    def dumps(self):
        return None

    def loads(self, state):
        pass


class PartDraftCommand:
    feature_name = "PartDraft"
    title = "PartDraft"
    tooltip = "Draft the selected solid directly with Open CASCADE"

    def GetResources(self):
        return {"MenuText": self.title, "ToolTip": self.tooltip, "Pixmap": DRAFT_ICON}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        doc = App.ActiveDocument
        selection = Gui.Selection.getSelectionEx()
        if len(selection) > 1 or (selection and selection[0].Object.Document != doc):
            QtWidgets.QMessageBox.information(Gui.getMainWindow(), "Draft", "Select a Part solid, its faces, or a standalone Draft to edit.")
            return
        sel = selection[0] if selection else None
        obj = sel.Object if sel else None
        # Selecting a whole standalone Draft edits it. Selecting faces starts a new feature.
        editing = sel is not None and not sel.SubElementNames and isinstance(getattr(obj, "Proxy", None), PartDraft)
        if obj is not None and (not obj.isDerivedFrom("Part::Feature") or not obj.Shape.Solids):
            QtWidgets.QMessageBox.information(Gui.getMainWindow(), "Draft", "Select an object containing a solid.")
            return
        if editing:
            obj.ViewObject.Proxy.doubleClicked(obj.ViewObject)
            return
        # Start the transaction before creation so Cancel removes the new feature.
        doc.openTransaction("Create Part Draft")
        try:
            feature = doc.addObject("Part::FeaturePython", self.feature_name)
            PartDraft(feature)
            feature.Label = self.title
            DraftTree(feature.ViewObject)
            faces = [name for name in sel.SubElementNames if name.startswith("Face")] if sel else []
            Gui.Control.showDialog(DraftPanel(feature, obj, faces))
        except Exception:
            doc.abortTransaction()
            raise


Gui.addCommand("Part_Draft", PartDraftCommand())
