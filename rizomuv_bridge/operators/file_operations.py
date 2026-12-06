# <pep8-80 compliant>

"""Manual export and import to and from RizomUV."""

import os
import subprocess
import tempfile
import bpy

from ..ma_utils import utils as mutil
from ..ma_utils import lua_functions as lua
from ..preferences import _detect_rizomuv

TEMP_PATH = os.path.join(tempfile.gettempdir(), "rizom_temp.fbx").replace("\\", "/")


def _get_prefs():
    """Fetch addon preferences regardless of extension module prefix.

    Falls back to an auto-detected path when the addon was registered
    manually (e.g. from a test harness) without a preferences entry.
    """
    for name, addon in bpy.context.preferences.addons.items():
        if name.endswith("rizomuv_bridge"):
            return addon.preferences

    class _FallbackPrefs:
        rizomuv_path = _detect_rizomuv()

    return _FallbackPrefs()


def _exit_local_view(context):
    """Leave local view when possible. Background contexts have no space_data."""
    space = getattr(context, "space_data", None)
    if space is None:
        return False
    try:
        if space.local_view:
            bpy.ops.view3d.localview(frame_selected=False)
            return True
    except (AttributeError, RuntimeError):
        pass
    return False


class ExportToRizom(bpy.types.Operator):
    """Send the UVs to RizomUV."""

    bl_description = "Export objects to a temp file and open it in RizomUV"
    bl_idname = "ruv.rizom_export"
    bl_label = "Export (RizomUV)"
    bl_options = {'REGISTER', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        """Check context is correct to run the operator."""
        return context.active_object is not None

    def uv_map_checks(self, objs):
        """Check UV maps are valid for use in Rizom."""
        if not objs:
            return False
        for obj in objs:
            uv_maps = obj.data.uv_layers
            for uvmap in uv_maps:
                name = uvmap.name
                if not name.isalnum():
                    self.report({'ERROR'}, "Invalid UV Map name: " + name)
                    return False

        count_check = len(objs[0].data.uv_layers)
        for obj in objs[1:]:
            if len(obj.data.uv_layers) != count_check:
                self.report({'ERROR'}, '"' + obj.name + '"'
                            + " UV map count is not equal to that of "
                            + '"' + objs[0].name + '"')
                return False
        return True

    def export_file(self, context):
        """Export to a temp FBX and launch RizomUV with the generated script."""
        act_obj = bpy.context.active_object
        sel_objs = mutil.get_sel_meshes()

        if not self.uv_map_checks(sel_objs):
            return

        out_objs = []
        for obj in sel_objs:
            new_obj = obj.copy()
            new_obj.name = obj.name + "_rizom"
            bpy.context.scene.collection.objects.link(new_obj)
            out_objs.append(new_obj)

        bpy.ops.object.select_all(action='DESELECT')

        for obj in out_objs:
            obj.select_set(True)
            obj.modifiers.clear()
            if obj.data.uv_layers:
                obj.data.uv_layers.active_index = 0

        bpy.ops.export_scene.fbx(
            filepath=TEMP_PATH, use_selection=True, global_scale=1.0,
            object_types={'MESH'}, use_mesh_edges=False, bake_anim=False,
            axis_forward='-Z', axis_up='Y'
        )

        bpy.ops.object.delete(use_global=False, confirm=False)

        for obj in sel_objs:
            obj.select_set(True)
        if act_obj and act_obj.name in bpy.data.objects:
            context.view_layer.objects.active = act_obj

        script = lua.write_script()
        prefs = _get_prefs()
        exe = prefs.rizomuv_path
        if not exe or not os.path.isfile(exe):
            self.report({'ERROR'}, "RizomUV executable not found: " + str(exe))
            return

        # RizomUV accepts -cfi<script> (command-file init) in 2025.
        subprocess.Popen([exe, TEMP_PATH, '-cfi' + script])
        self.report({'INFO'}, "Sent %d object(s) to RizomUV" % len(sel_objs))

    def execute(self, context):
        """Operator execution code."""
        was_local = _exit_local_view(context)
        try:
            self.export_file(context)
        finally:
            if was_local:
                try:
                    bpy.ops.view3d.localview(frame_selected=False)
                except RuntimeError:
                    pass
        return {'FINISHED'}


def _ensure_in_view_layer(context, obj):
    """Make an imported object reachable from the active view layer.

    The FBX importer can link objects into a collection that the current
    view layer has excluded (or that belongs to another scene), which makes
    ``view_layer.objects.active = obj`` raise "ViewLayer does not contain".
    First try to un-exclude the holding collection, then fall back to
    re-linking the object into the view layer's active collection.
    """
    if obj is None:
        return False
    if obj.name in context.view_layer.objects:
        return True

    def enable(layer_coll):
        if obj.name in layer_coll.collection.objects:
            layer_coll.exclude = False
            layer_coll.hide_viewport = False
            return True
        for child in layer_coll.children:
            if enable(child):
                return True
        return False

    try:
        enable(context.view_layer.layer_collection)
    except (AttributeError, RuntimeError):
        pass
    if obj.name in context.view_layer.objects:
        return True

    try:
        target = context.view_layer.active_layer_collection.collection
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        target.objects.link(obj)
    except (AttributeError, RuntimeError):
        pass
    return obj.name in context.view_layer.objects


class ImportFromRizom(bpy.types.Operator):
    """Get the UVs from RizomUV."""

    bl_description = "Import UVs from RizomUV"
    bl_idname = "ruv.rizom_import"
    bl_label = "Import (RizomUV)"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    @classmethod
    def poll(cls, context):
        """Check context is correct to run the operator."""
        return context.active_object is not None

    @staticmethod
    def import_file(context):
        """Import the file, transfer the UVs and delete imported objects."""
        act_obj = bpy.context.active_object
        sel_objs = mutil.get_sel_meshes()

        if not os.path.isfile(TEMP_PATH):
            raise FileNotFoundError(TEMP_PATH)

        uv_maps = len(act_obj.data.uv_layers)

        # Compare by NAME and keep only names, never Object references: the
        # FBX importer deletes/recreates datablocks and can leave stale RNA
        # pointers in any cached Object list. Resolve names lazily below.
        before_names = set(bpy.data.objects.keys())
        bpy.ops.import_scene.fbx(filepath=TEMP_PATH)
        new_names = [n for n in bpy.data.objects.keys() if n not in before_names]
        mesh_names = [n for n in new_names
                      if n in bpy.data.objects
                      and bpy.data.objects[n].type == 'MESH']

        bpy.ops.object.select_all(action='DESELECT')

        for obj in sel_objs:
            import_name = obj.name + "_rizom"
            # Only consider objects created by THIS import. Looking up the
            # name in bpy.data.objects can pick up a stale "_rizom" copy left
            # by a previous import, which may live outside this view layer
            # and trigger "ViewLayer does not contain object".
            resolved_name = next(
                (n for n in mesh_names if n == import_name), None)
            if resolved_name is None:
                # FBX importer may sanitize/rename (spaces, dots, non-ASCII,
                # or add .001 on name clash). Fall back to import order.
                idx = list(sel_objs).index(obj)
                if idx < len(mesh_names):
                    resolved_name = mesh_names[idx]
                elif mesh_names:
                    resolved_name = mesh_names[0]
            if resolved_name is None or resolved_name not in bpy.data.objects:
                raise KeyError(import_name)
            import_obj = bpy.data.objects[resolved_name]

            if not _ensure_in_view_layer(context, import_obj):
                raise RuntimeError(
                    "Imported object not in view layer: " + import_name)

            # join_uvs copies UVs FROM the active object TO the selected ones.
            # Both objects must be selected and the Rizom copy must be active.
            obj.select_set(True)
            import_obj.select_set(True)
            context.view_layer.objects.active = import_obj

            og_index = obj.data.uv_layers.active_index
            for uv_index in range(uv_maps):
                if (uv_index >= len(obj.data.uv_layers)
                        or uv_index >= len(import_obj.data.uv_layers)):
                    break
                obj.data.uv_layers.active_index = uv_index
                import_obj.data.uv_layers.active_index = uv_index
                bpy.ops.object.join_uvs()

            obj.data.uv_layers.active_index = og_index

            bpy.ops.object.select_all(action='DESELECT')
            import_obj.select_set(True)
            bpy.ops.object.delete(use_global=False, confirm=False)

        for obj in sel_objs:
            if obj.name in bpy.data.objects:
                obj.select_set(True)
        if act_obj and act_obj.name in bpy.data.objects:
            context.view_layer.objects.active = act_obj

    def execute(self, context):
        """Operator execution code."""
        was_local = _exit_local_view(context)
        try:
            self.import_file(context)
        except (KeyError, FileNotFoundError) as err:
            self.report({'ERROR'}, "Import failed: " + str(err))
        except RuntimeError as err:
            self.report({'ERROR'}, "Import failed: " + str(err))
        finally:
            if was_local:
                try:
                    bpy.ops.view3d.localview(frame_selected=False)
                except RuntimeError:
                    pass
        return {'FINISHED'}
