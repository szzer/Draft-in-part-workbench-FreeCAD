"""Draft a Part solid directly with Open CASCADE and rebuild adjoining tangent fillets.

All intermediate shapes live in memory. The document stores the source links,
draft parameters and final shape on the PartDraft feature.
"""
from math import radians
import FreeCAD as App
import Part


def planar(face):
    return isinstance(face.Surface, Part.Plane)


def normal(face, point):
    # Convert the 3D point to surface coordinates before evaluating the face normal.
    return face.normalAt(*face.Surface.parameter(point))


def rounds(shape):
    """Find cylindrical rounds that join two tangent planar supports."""
    found = []
    for fillet in shape.Faces:
        if not isinstance(fillet.Surface, Part.Cylinder):
            continue
        supports = []
        # Inspect the neighboring faces along each edge of this cylindrical surface.
        for edge in fillet.Edges:
            p = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
            for face in shape.ancestorsOfType(edge, Part.Face):
                # At the edge midpoint, parallel or opposite normals indicate a shared tangent plane.
                if planar(face) and abs(normal(face, p).dot(normal(fillet, p))) > 1 - 1e-8:
                    if not any(face.isSame(old) for old in supports):
                        supports.append(face)
        if len(supports) == 2:
            found.append((fillet, supports))
    return found


def support_name(shape, original):
    # Try the original face identity first; unaffected faces may survive the operation unchanged.
    for i, face in enumerate(shape.Faces, 1):
        if face.isSame(original):
            return "Face%d" % i
    # Defeaturing extends a support on its original plane. Match by overlap
    # so disconnected coplanar patches cannot be mistaken for one another.
    matches = ["Face%d" % i for i, face in enumerate(shape.Faces, 1)
               if planar(face) and planar(original)
               and abs(face.Surface.Axis.dot(original.Surface.Axis)) > 1 - 1e-8
               and face.common(original).Area > original.Area * 0.99999]
    if len(matches) != 1:
        raise ValueError("Could not identify the support face after removing the fillet.")
    return matches[0]


def pull_vector(ref):
    if not ref:
        return None
    obj, names = ref
    if not names and hasattr(obj, "getDirection"):
        return obj.getDirection()
    if not names and obj.isDerivedFrom("PartDesign::Line"):
        return obj.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    edge = obj.getSubObject(names[0]) if names else None
    if getattr(edge, "ShapeType", "") == "Edge" and isinstance(edge.Curve, Part.Line):
        return edge.Curve.Direction
    raise ValueError("Choose a straight edge or datum line for the pull direction.")


def neutral_plane(ref, pull, first_face):
    if ref:
        obj, names = ref
        if not names and any(obj.isDerivedFrom(t) for t in
                             ("App::Plane", "PartDesign::Plane", "Part::Part2DObject")):
            placement = obj.getGlobalPlacement()
            return placement.Base, placement.Rotation.multVec(App.Vector(0, 0, 1))
        item = obj.getSubObject(names[0]) if names else None
        if getattr(item, "ShapeType", "") == "Face" and isinstance(item.Surface, Part.Plane):
            return item.Surface.Position, item.Surface.Axis
        if getattr(item, "ShapeType", "") == "Edge" and isinstance(item.Curve, Part.Line):
            if pull is not None and abs(item.Curve.Direction.dot(pull)) < 1e-7:
                return item.valueAt(item.FirstParameter), pull
        raise ValueError("Choose a planar face, datum plane, or straight edge perpendicular to the pull direction.")

    # Infer the neutral plane from the first usable edge of the selected face.
    for edge in first_face.Edges:
        if edge.isClosed():
            if isinstance(edge.Curve, Part.Circle):
                return edge.valueAt(edge.FirstParameter), edge.Curve.Axis
            continue
        chord = edge.valueAt(edge.LastParameter) - edge.valueAt(edge.FirstParameter)
        if chord.Length < 1e-7:
            continue
        point = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        lines = Part.Plane(point, chord).intersect(first_face.Surface)
        for line in lines:
            if isinstance(line, Part.Line):
                return point, line.Direction
    raise ValueError("Select a neutral plane for these faces.")


class PartDraft:
    """Store the draft parameters and recompute the result from the selected faces."""

    def __init__(self, obj):
        # Store inputs as document properties so they survive saving and can trigger a recompute.
        for kind, name in (("LinkSub", "Base"),
                           ("LinkSub", "NeutralPlane"), ("LinkSub", "PullDirection"),
                           ("Angle", "Angle"), ("Bool", "Reversed")):
            obj.addProperty("App::Property" + kind, name, "Draft")
        obj.Angle = 1.5
        obj.Proxy = self

    def execute(self, obj):
        if not obj.Base:
            return
        from OCC.Core.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
        from OCC.Core.TopTools import TopTools_ListIteratorOfListOfShape
        from OCC.Core.TopoDS import topods
        from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Pln

        base, names = obj.Base
        shape = base.Shape
        if not names or not obj.Angle.Value:
            obj.Shape = shape.copy()
            return
        selected = [shape.getElement(name) for name in names]
        candidates = rounds(shape)
        picked = list(selected)
        for fillet, supports in candidates:
            if any(fillet.isSame(face) for face in picked):
                # If only the round was picked, taper its two flanks together.
                # Explicitly picked flanks take precedence.
                if not any(s.isSame(face) for s in supports for face in picked):
                    for support in supports:
                        if not any(support.isSame(face) for face in selected):
                            selected.append(support)
        blends = [(fillet, supports) for fillet, supports in candidates
                  if any(s.isSame(face) for s in supports for face in selected)]
        sharp = shape
        if blends:
            if len(shape.Solids) != 1:
                raise ValueError("Drafting a tangent fillet requires a single solid.")
            sharp = shape.Solids[0].defeaturing([fillet for fillet, _ in blends])
            if sharp.isNull() or not sharp.isValid() or len(sharp.Faces) >= len(shape.Faces):
                raise ValueError("Cannot remove the adjacent fillets cleanly.")
            # Selected fillets in this group are rebuilt on their drafted supports.
            # Only map faces that still exist on the sharp solid.
            selected = [sharp.getElement(support_name(sharp, face)) for face in selected
                        if not any(face.isSame(fillet) for fillet, _ in blends)]
        pull = pull_vector(obj.PullDirection)
        point, axis = neutral_plane(obj.NeutralPlane, pull, selected[0])
        direction = gp_Dir(*(pull if pull is not None else axis))
        plane = gp_Pln(gp_Pnt(*point), gp_Dir(*axis))
        angle = radians(obj.Angle.Value) * (-1 if obj.Reversed else 1)

        # Pass the actual topology to OCCT. Face handles belong to the same input shape.
        engine = BRepOffsetAPI_DraftAngle(Part.__toPythonOCC__(sharp))
        for face in selected:
            target = topods.Face(Part.__toPythonOCC__(face))
            changed = engine.ModifiedFaces()
            iterator = TopTools_ListIteratorOfListOfShape(changed)
            while iterator.More() and not target.IsSame(iterator.Value()):
                iterator.Next()
            if iterator.More():
                continue
            engine.Add(target, direction, angle, plane)
            if not engine.AddDone():
                raise ValueError("The selected face cannot be drafted with these references.")
        engine.Build()
        if not engine.IsDone():
            raise ValueError("The draft could not be built. Check the angle and neutral plane.")
        result = Part.__fromPythonOCC__(engine.Shape())

        # Follow the two supports through OCCT's history to locate their new common edge.
        groups = {}
        for fillet, supports in blends:
            pair = []
            for support in supports:
                original = sharp.getElement(support_name(sharp, support))
                updated = engine.ModifiedShape(Part.__toPythonOCC__(original))
                pair.append(original if updated.IsNull() else Part.__fromPythonOCC__(updated))
            shared = [e for e in pair[0].Edges if any(e.isSame(f) for f in pair[1].Edges)]
            if len(shared) != 1:
                raise ValueError("Cannot identify the edge for the original fillet.")
            groups.setdefault(fillet.Surface.Radius, []).append(shared[0])
        for radius, edges in groups.items():
            resolved = []
            for edge in edges:
                matches = [e for e in result.Edges if e.isSame(edge)]
                if not matches:
                    matches = [e for e in result.Edges if e.common(edge).Length > 1e-7]
                if len(matches) != 1:
                    raise ValueError("Cannot trace the edge after rebuilding an adjacent fillet.")
                resolved.append(matches[0])
            result = result.makeFillet(radius, resolved)
        if result.isNull() or not result.isValid() or not result.Solids:
            raise ValueError("The draft did not produce a valid solid.")
        obj.Shape = result


# FreeCAD stores the proxy class name in existing FCStd documents.
DirectDraft = PartDraft
