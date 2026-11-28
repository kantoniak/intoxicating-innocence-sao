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


def load_texture(filepath: Path) -> bpy.types.Image | None:
    if not filepath.is_file():
        print(f"Warning: texture not found at {filepath}")
        return None

    image = bpy.data.images.load(str(filepath))
    image.name = filepath.stem
    image.colorspace_settings.name = "Non-Color"
    return image


def create_uv_sampler_pipeline() -> bpy.types.GeometryNodeTree:
    node_group = bpy.data.node_groups.new(
        name="displacement-sampler", type="GeometryNodeTree")

    # Input sockets
    node_group.interface.new_socket(
        name="Displacement texture",
        in_out="INPUT",
        socket_type="NodeSocketImage",
    )
    node_group.interface.new_socket(
        name="Factor texture",
        in_out="INPUT",
        socket_type="NodeSocketImage",
    )
    uv_socket = node_group.interface.new_socket(
        name="UV map",
        in_out="INPUT",
        socket_type="NodeSocketString",
    )
    uv_socket.default_value = "UVMap"

    # Output sockets
    node_group.interface.new_socket(
        name="Displacement",
        in_out="OUTPUT",
        socket_type="NodeSocketFloat",
    )
    node_group.interface.new_socket(
        name="Factor",
        in_out="OUTPUT",
        socket_type="NodeSocketFloat",
    )

    # Nodes
    nodes = node_group.nodes
    group_in = nodes.new("NodeGroupInput")
    group_in.location = (-550, 35)

    group_out = nodes.new("NodeGroupOutput")
    group_out.location = (550, 50)

    uv_vec = nodes.new("GeometryNodeInputNamedAttribute")
    uv_vec.label = "UV Map"
    uv_vec.data_type = "FLOAT_VECTOR"
    uv_vec.location = (-100, -15)

    tex_disp = nodes.new("GeometryNodeImageTexture")
    tex_disp.label = "Displacement texel"
    tex_disp.interpolation = "Cubic"
    tex_disp.extension = "CLIP"
    tex_disp.location = (100, 130)

    tex_factor = nodes.new("GeometryNodeImageTexture")
    tex_factor.label = "Factor texel"
    tex_factor.interpolation = "Cubic"
    tex_factor.extension = "CLIP"
    tex_factor.location = (100, -70)

    # Links
    links = node_group.links
    links.new(group_in.outputs["UV map"], uv_vec.inputs["Name"])
    links.new(group_in.outputs["Displacement texture"], tex_disp.inputs["Image"])
    links.new(group_in.outputs["Factor texture"], tex_factor.inputs["Image"])
    links.new(uv_vec.outputs["Attribute"], tex_disp.inputs["Vector"])
    links.new(uv_vec.outputs["Attribute"], tex_factor.inputs["Vector"])
    links.new(tex_disp.outputs["Color"], group_out.inputs["Displacement"])
    links.new(tex_factor.outputs["Color"], group_out.inputs["Factor"])

    return node_group


def create_displacement_pipeline() -> bpy.types.GeometryNodeTree:
    node_group = bpy.data.node_groups.new(
        name="texture-based-displacement", type="GeometryNodeTree")

    # Input sockets
    node_group.interface.new_socket(
        name="Geometry",
        in_out="INPUT",
        socket_type="NodeSocketGeometry",
    )

    subdiv_socket = node_group.interface.new_socket(
        name="Subdivision level",
        in_out="INPUT",
        socket_type="NodeSocketInt",
    )
    subdiv_socket.min_value = 0
    subdiv_socket.max_value = 6
    subdiv_socket.default_value = 4

    node_group.interface.new_socket(
        name="Displacement texture",
        in_out="INPUT",
        socket_type="NodeSocketImage",
    )

    node_group.interface.new_socket(
        name="Factor texture",
        in_out="INPUT",
        socket_type="NodeSocketImage",
    )

    uv_socket = node_group.interface.new_socket(
        name="UV map",
        in_out="INPUT",
        socket_type="NodeSocketString",
    )
    uv_socket.default_value = "UVMap"

    # Output socket
    node_group.interface.new_socket(
        name="Geometry",
        in_out="OUTPUT",
        socket_type="NodeSocketGeometry",
    )

    # Input and output nodes
    nodes = node_group.nodes
    group_in = nodes.new("NodeGroupInput")
    group_in.location = (-200, 0)

    group_out = nodes.new("NodeGroupOutput")
    group_out.location = (200, 0)

    # Subdivide
    subdivide = nodes.new("GeometryNodeSubdivideMesh")
    subdivide.location = (0, 0)

    # Texture sampling
    uv_sampler = nodes.new("GeometryNodeGroup")
    uv_sampler.node_tree = create_uv_sampler_pipeline()
    uv_sampler.label = "Read UV-based displacement"
    uv_sampler.width = 240

    # Links
    links = node_group.links
    links.new(group_in.outputs["Geometry"], subdivide.inputs["Mesh"])
    links.new(group_in.outputs["Subdivision level"], subdivide.inputs["Level"])

    links.new(
        group_in.outputs["Displacement texture"],
        uv_sampler.inputs["Displacement texture"])
    links.new(
        group_in.outputs["Factor texture"],
        uv_sampler.inputs["Factor texture"])
    links.new(group_in.outputs["UV map"], uv_sampler.inputs["UV map"])

    links.new(subdivide.outputs["Mesh"], group_out.inputs["Geometry"])

    return node_group


def add_displacement_modifier(
    obj: bpy.types.Object,
    node_group: bpy.types.GeometryNodeTree,
    subdivision_level: int,
    displacement_texture: bpy.types.Image,
    factor_texture: bpy.types.Image
) -> bpy.types.NodesModifier:
    modifier = obj.modifiers.new(name="GeometryNodes", type="NODES")
    modifier.node_group = node_group

    items = node_group.interface.items_tree
    inputs = modifier.properties.inputs

    def set_value(name: str, value) -> None:
        getattr(inputs, items[name].identifier).value = value

    set_value("Subdivision level", subdivision_level)
    set_value("Displacement texture", displacement_texture)
    set_value("Factor texture", factor_texture)

    return modifier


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

    # Create the node group
    displacement_pipeline = create_displacement_pipeline()

    # Load textures
    tex_base = (
        load_texture(ASSETS_DIR / "texture-base.dds") or
        load_texture(ASSETS_DIR / "texture-base-placeholder.png"))
    tex_prong = (
        load_texture(ASSETS_DIR / "texture-prong.dds") or
        load_texture(ASSETS_DIR / "texture-prong-placeholder.png"))
    tex_factor_base = load_texture(
        ASSETS_DIR / "texture-displacement-factor-base.png")
    tex_factor_prong = load_texture(
        ASSETS_DIR / "texture-displacement-factor-prong.png")

    assert tex_base is not None, "Missing base texture"
    assert tex_prong is not None, "Missing prong texture"
    assert tex_factor_base is not None, "Missing base factor texture"
    assert tex_factor_prong is not None, "Missing prong factor texture"

    # Load and transform objects
    def to_euler_rotation(x, y, z):
        return tuple(math.radians(a) for a in (x, y, z))

    mask_base = import_obj(ASSETS_DIR / "mask-base.obj", "mask-base")
    add_displacement_modifier(mask_base, displacement_pipeline,
        subdivision_level=4,
        displacement_texture=tex_base,
        factor_texture=tex_factor_base)

    prong_center = import_obj(ASSETS_DIR / "mask-prong.obj", "mask-prong-center")
    prong_center.location = (0.0, 0.026577, 0.001695)
    prong_center.rotation_euler = to_euler_rotation(-14.68, 0.0, 0.0)

    add_displacement_modifier(prong_center, displacement_pipeline,
        subdivision_level=3,
        displacement_texture=tex_prong,
        factor_texture=tex_factor_prong)

    prong_side = import_obj(ASSETS_DIR / "mask-prong.obj", "mask-prong-side")
    prong_side.location = (0.011885, 0.022766, 0.00087)
    prong_side.rotation_euler = to_euler_rotation(-18.949, 7.6245, -32.057)

    add_displacement_modifier(prong_side, displacement_pipeline,
        subdivision_level=3,
        displacement_texture=tex_prong,
        factor_texture=tex_factor_prong)

    prong_side_mirror = prong_side.modifiers.new(name="Mirror", type="MIRROR")
    prong_side_mirror.use_axis = (True, False, False)
    prong_side_mirror.mirror_object = prong_center

    # Export STL
    output_stl_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.stl_export(filepath=str(output_stl_path), global_scale=1000.0)

    # Save .blend if requested
    if output_blend_path is not None:
        # Select mask base in the editor
        bpy.ops.object.select_all(action="DESELECT")
        mask_base.select_set(True)
        bpy.context.view_layer.objects.active = mask_base

        # Switch the bottom pane from the timeline to the node editor and our pipeline
        for area in bpy.context.screen.areas if bpy.context.screen else []:
            if area.type == "DOPESHEET_EDITOR":
                area.type = "NODE_EDITOR"
                space = area.spaces.active
                space.tree_type = "GeometryNodeTree"
                space.node_tree = displacement_pipeline

        # Save file
        output_blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(output_blend_path))


if __name__ == "__main__":
    main()
