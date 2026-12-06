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

        bpy.ops.import_scene.fbx(filepath=TEMP_PATH)

        bpy.ops.object.select_all(action='DESELECT')

        for obj in sel_objs:
            import_name = obj.name + "_rizom"
            if import_name not in bpy.data.objects:
                raise KeyError(import_name)
            import_obj = bpy.data.objects[import_name]
            obj.select_set(True)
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
