import argparse
import sys


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="enhance",
        description="Image enhancement for live sources and files.",
    )
    sub = p.add_subparsers(dest="mode", metavar="MODE")

    sub.add_parser("source", help="Choose and enhance a screen, window, or camera")
    sub.add_parser("file", help="Choose and enhance an image or PDF")

    return p


def main() -> None:
    parser = _parser()
    args = parser.parse_args()

    if args.mode is None:
        parser.print_help()
        sys.exit(0)

    if args.mode == "source":
        from enhance.input.sources import run
    elif args.mode == "file":
        from enhance.input.file import run
    else:
        parser.print_help()
        sys.exit(1)

    run(args)


if __name__ == "__main__":
    main()
