import argparse
import math
from pathlib import Path

import bpy

# Resolve paths
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_STL_PATH = SCRIPT_DIR / "exports" / "mask.stl"
DEFAULT_BLEND_PATH = SCRIPT_DIR / "exports" / "mask.blend"
ASSETS_DIR = SCRIPT_DIR / "assets"


def import_obj(
        filepath: Path,
        name: str,
        collection: bpy.types.Collection | None = None) -> bpy.types.Object:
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

    # Select collection if set:
    if collection is not None:
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        collection.objects.link(obj)

    return obj


def load_texture(filepath: Path, color_space: str = "sRGB") -> bpy.types.Image | None:
    if not filepath.is_file():
        print(f"Warning: texture not found at {filepath}")
        return None

    image = bpy.data.images.load(str(filepath))
    image.name = filepath.stem
    image.colorspace_settings.name = color_space
    return image


def configure_float_curve(
    curve_node: bpy.types.ShaderNodeFloatCurve,
    curve_points: list[tuple[tuple[float, float], str]],
) -> None:
    curve = curve_node.mapping.curves[0]

    while len(curve.points) > len(curve_points):
        curve.points.remove(curve.points[0])
    while len(curve.points) < len(curve_points):
        curve.points.new(0.5, 0.5)

    for idx, (loc, handle) in enumerate(curve_points):
        curve.points[idx].location = loc
        curve.points[idx].handle_type = handle

    curve_node.mapping.update()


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

    flip_socket = node_group.interface.new_socket(
        name="Flip direction",
        in_out="INPUT",
        socket_type="NodeSocketBool",
    )
    flip_socket.default_value = False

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

    # Displacement strength
    strength_frame = nodes.new("NodeFrame")
    strength_frame.label = "Compute displacement strength"
    strength_frame.label_size = 16

    invert = nodes.new("ShaderNodeMath")
    invert.label = "Invert luminosity"
    invert.operation = "SUBTRACT"
    invert.inputs[0].default_value = 1.0
    invert.parent = strength_frame

    apply_curve = nodes.new("ShaderNodeFloatCurve")
    apply_curve.label = "Adjust luminosity"
    apply_curve.parent = strength_frame
    configure_float_curve(
        apply_curve,
        [
            ((0.281088, 0.0), "AUTO"),
            ((0.445596, 0.066176), "AUTO"),
            ((0.766839, 0.286765), "AUTO"),
            ((1.0, 1.0), "VECTOR"),
        ],
    )

    apply_factor = nodes.new("ShaderNodeMath")
    apply_factor.label = "Apply strength factor"
    apply_factor.operation = "MULTIPLY"
    apply_factor.parent = strength_frame

    # Displacement vector
    vector_frame = nodes.new("NodeFrame")
    vector_frame.label = "Compute displacement vector"
    vector_frame.label_size = 16

    to_meters = nodes.new("ShaderNodeMath")
    to_meters.label = "Scale to 1mm"
    to_meters.operation = "MULTIPLY"
    to_meters.inputs[1].default_value = 0.001
    to_meters.parent = vector_frame

    dir_switch = nodes.new("GeometryNodeSwitch")
    dir_switch.label = "Optionally flip direction"
    dir_switch.input_type = "FLOAT"
    dir_switch.inputs["False"].default_value = 1.0
    dir_switch.inputs["True"].default_value = -1.0
    dir_switch.parent = vector_frame

    flip_dir = nodes.new("ShaderNodeMath")
    flip_dir.label = "Apply direction"
    flip_dir.operation = "MULTIPLY"
    flip_dir.parent = vector_frame

    normal = nodes.new("GeometryNodeInputNormal")
    normal.parent = vector_frame

    along_normal = nodes.new("ShaderNodeVectorMath")
    along_normal.label = "Along normals"
    along_normal.operation = "MULTIPLY"
    along_normal.parent = vector_frame

    # Adjust position
    set_pos = nodes.new("GeometryNodeSetPosition")
    set_pos.label = "Apply displacement"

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

    links.new(uv_sampler.outputs["Displacement"], invert.inputs[1])
    links.new(invert.outputs["Value"], apply_curve.inputs["Value"])
    links.new(apply_curve.outputs["Value"], apply_factor.inputs[0])
    links.new(uv_sampler.outputs["Factor"], apply_factor.inputs[1])

    links.new(apply_factor.outputs["Value"], to_meters.inputs[0])
    links.new(to_meters.outputs["Value"], flip_dir.inputs[0])

    links.new(group_in.outputs["Flip direction"], dir_switch.inputs["Switch"])
    links.new(dir_switch.outputs["Output"], flip_dir.inputs[1])

    links.new(normal.outputs["Normal"], along_normal.inputs[0])
    links.new(flip_dir.outputs["Value"], along_normal.inputs[1])

    links.new(subdivide.outputs["Mesh"], set_pos.inputs["Geometry"])
    links.new(along_normal.outputs["Vector"], set_pos.inputs["Offset"])
    links.new(set_pos.outputs["Geometry"], group_out.inputs["Geometry"])

    # Positions
    group_in.location = (-1600, 0)
    subdivide.location = (-1350, 0)
    uv_sampler.location = (-575, -675)

    strength_frame.location = (-175, -75)
    invert.location = (25, -350)
    apply_curve.location = (275, -25)
    apply_factor.location = (650, -300)

    vector_frame.location = (750, -550)
    to_meters.location = (25, -150)
    dir_switch.location = (25, -300)
    flip_dir.location = (250, -150)
    normal.location = (250, -50)
    along_normal.location = (425, -25)

    set_pos.location = (1625, 0)
    group_out.location = (1900, 0)

    return node_group


def add_displacement_modifier(
    obj: bpy.types.Object,
    node_group: bpy.types.GeometryNodeTree,
    subdivision_level: int,
    displacement_texture: bpy.types.Image,
    factor_texture: bpy.types.Image,
    flip_direction: bool = False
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
    set_value("Flip direction", flip_direction)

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
        ASSETS_DIR / "texture-displacement-factor-base.png", color_space="Non-Color")
    tex_factor_prong = load_texture(
        ASSETS_DIR / "texture-displacement-factor-prong.png", color_space="Non-Color")

    assert tex_base is not None, "Missing base texture"
    assert tex_prong is not None, "Missing prong texture"
    assert tex_factor_base is not None, "Missing base factor texture"
    assert tex_factor_prong is not None, "Missing prong factor texture"

    # Load and transform objects
    def to_euler_rotation(x, y, z):
        return tuple(math.radians(a) for a in (x, y, z))

    parts_collection = bpy.data.collections.new("Mask parts")
    bpy.context.scene.collection.children.link(parts_collection)
    bpy.context.view_layer.layer_collection.children["Mask parts"].hide_viewport = True

    mask_base = import_obj(
        ASSETS_DIR / "mask-base.obj",
        "mask-base",
        collection=parts_collection)
    add_displacement_modifier(mask_base, displacement_pipeline,
        subdivision_level=4,
        displacement_texture=tex_base,
        factor_texture=tex_factor_base)

    prong_center = import_obj(
        ASSETS_DIR / "mask-prong.obj",
        "mask-prong-center",
        collection=parts_collection)
    prong_center.location = (0.0, 0.026577, 0.001695)
    prong_center.rotation_euler = to_euler_rotation(-14.68, 0.0, 0.0)

    add_displacement_modifier(prong_center, displacement_pipeline,
        subdivision_level=3,
        displacement_texture=tex_prong,
        factor_texture=tex_factor_prong,
        flip_direction=True)

    prong_side = import_obj(
        ASSETS_DIR / "mask-prong.obj",
        "mask-prong-side",
        collection=parts_collection)
    prong_side.location = (0.011885, 0.022766, 0.00087)
    prong_side.rotation_euler = to_euler_rotation(-18.949, 7.6245, -32.057)

    add_displacement_modifier(prong_side, displacement_pipeline,
        subdivision_level=3,
        displacement_texture=tex_prong,
        factor_texture=tex_factor_prong,
        flip_direction=True)

    prong_side_mirror = prong_side.modifiers.new(name="Mirror", type="MIRROR")
    prong_side_mirror.use_axis = (True, False, False)
    prong_side_mirror.mirror_object = prong_center

    # Combine parts through a boolean union
    mask_union = bpy.data.objects.new("Mask", bpy.data.meshes.new("empty"))
    bpy.context.scene.collection.objects.link(mask_union)

    bool_mod = mask_union.modifiers.new(name="Union", type="BOOLEAN")
    bool_mod.operation = "UNION"
    bool_mod.operand_type = "COLLECTION"
    bool_mod.collection = parts_collection
    bool_mod.solver = "FLOAT"

    # Select the union object
    bpy.ops.object.select_all(action="DESELECT")
    mask_union.select_set(True)
    bpy.context.view_layer.objects.active = mask_union

    # Export STL
    output_stl_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.stl_export(
        filepath=str(output_stl_path),
        global_scale=1000.0,
        export_selected_objects=True)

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
