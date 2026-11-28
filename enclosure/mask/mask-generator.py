import argparse
from pathlib import Path

import bpy

# Resolve paths
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_STL_PATH = SCRIPT_DIR / "exports" / "mask.stl"
DEFAULT_BLEND_PATH = SCRIPT_DIR / "exports" / "mask.blend"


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
