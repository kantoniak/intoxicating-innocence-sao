from argparse import ArgumentParser


def main() -> None:
    parser = ArgumentParser(description="Mask generator")
    parser.add_argument(
        "-t", "--test", action="store_true", help="Run in test mode"
    )
    args = parser.parse_args()
    print("Hello, World! " + (" [TEST]" if args.test else ""))


if __name__ == "__main__":
    main()
