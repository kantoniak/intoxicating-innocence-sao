import argparse
import math
from pathlib import Path

import bpy

# Resolve paths
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_STL_PATH = SCRIPT_DIR / "exports" / "mask.stl"
DEFAULT_BLEND_PATH = SCRIPT_DIR / "exports" / "mask.blend"
ASSETS_DIR = SCRIPT_DIR / "assets"


def import_obj(filepath: Path, name: str) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.obj_import(filepath=str(filepath))

    imported = bpy.context.selected_objects
    if not imported:
        raise RuntimeError(f"No objects were imported from {filepath}")

    obj = imported[0]
    obj.name = name
    if obj.data is not None:
        obj.data.name = name

    # Apply Blender's upright direction aligment transformation
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    return obj


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mask generator")
    parser.add_argument(
        "-o", "--output",
        type=Path, default=DEFAULT_STL_PATH,
        help=f"Output STL file path (default: {DEFAULT_STL_PATH})",
    )
    parser.add_argument(
        "--output-blend", nargs="?",
        type=Path, const=DEFAULT_BLEND_PATH, default=None,
        help=f"Output Blender file path (default: {DEFAULT_BLEND_PATH})",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_stl_path = args.output.resolve()
    output_blend_path = args.output_blend.resolve() \
        if args.output_blend else None

    print("=== Mask generator ===")
    print(f"STL output: {args.output}")
    print(f"Blend output: {args.output_blend}")

    # Set up empty scene, set zoom for each active 3D space
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.clip_start = 0.0001
            space.region_3d.view_location = (0.0, 0.0, 0.0)
            space.region_3d.view_distance = 0.08

    # Load and transform objects
    def to_euler_rotation(x, y, z):
        return tuple(math.radians(a) for a in (x, y, z))

    import_obj(ASSETS_DIR / "mask-base.obj", "mask-base")

    prong_center = import_obj(ASSETS_DIR / "mask-prong.obj", "mask-prong-center")
    prong_center.location = (0.0, 0.026577, 0.001695)
    prong_center.rotation_euler = to_euler_rotation(-14.68, 0.0, 0.0)

    prong_side = import_obj(ASSETS_DIR / "mask-prong.obj", "mask-prong-side")
    prong_side.location = (0.011885, 0.022766, 0.00087)
    prong_side.rotation_euler = to_euler_rotation(-18.949, 7.6245, -32.057)

    prong_side_mirror = prong_side.modifiers.new(name="Mirror", type="MIRROR")
    prong_side_mirror.use_axis = (True, False, False)
    prong_side_mirror.mirror_object = prong_center

    # Export STL
    output_stl_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.stl_export(filepath=str(output_stl_path), global_scale=1000.0)

    # Save .blend if requested
    if output_blend_path is not None:
        output_blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(output_blend_path))


if __name__ == "__main__":
    main()
