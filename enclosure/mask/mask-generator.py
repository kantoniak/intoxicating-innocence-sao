import argparse
from pathlib import Path

import bpy


def parse_args() -> argparse.Namespace:
    # Resolve default paths
    script_dir = Path(__file__).resolve().parent
    default_stl_path = script_dir / "exports" / "mask.stl"
    default_blend_path = script_dir / "exports" / "mask.blend"

    parser = argparse.ArgumentParser(description="Mask generator")
    parser.add_argument(
        "-o", "--output",
        type=Path, default=default_stl_path,
        help=f"Output STL file path (default: {default_stl_path})",
    )
    parser.add_argument(
        "--output-blend", nargs="?",
        type=Path, const=default_blend_path, default=None,
        help=f"Output Blender file path (default: {default_blend_path})",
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

    # Set up empty scene
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Export STL
    output_stl_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.stl_export(filepath=str(output_stl_path), global_scale=1000.0)

    # Save .blend if requested
    if output_blend_path is not None:
        output_blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(output_blend_path))


if __name__ == "__main__":
    main()
