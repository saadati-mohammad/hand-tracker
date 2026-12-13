"""Command-line and packaged-app entry point for Air Violin Studio."""

from __future__ import annotations

import argparse
import sys

from . import __version__


def _report_startup_error(title: str, message: str) -> None:
    """Show actionable errors in a GUI bundle, while retaining CLI diagnostics."""
    stream = getattr(sys, "stderr", None)
    if stream is not None:
        try:
            print(f"{title}: {message}", file=stream)
        except (OSError, RuntimeError):
            pass

    if not getattr(sys, "frozen", False):
        return

    if sys.platform == "win32":
        try:
            import ctypes

            message_box = ctypes.windll.user32.MessageBoxW
            message_box.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint)
            message_box.restype = ctypes.c_int
            message_box(None, str(message), title, 0x10 | 0x40000)
            return
        except Exception:
            pass

    try:
        from tkinter import Tk, messagebox

        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        messagebox.showerror(title, str(message), parent=root)
        root.destroy()
    except Exception:
        pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="air-violin",
        description="Play a virtual violin with webcam-tracked hand and bow movement.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--camera", type=int, metavar="N", help="camera index (default: probe available cameras)")
    parser.add_argument("--width", type=int, help="requested webcam width")
    parser.add_argument("--height", type=int, help="requested webcam height")
    parser.add_argument("--outdir", default=None, help="directory for explicitly recorded video/landmarks")
    parser.add_argument("--no-mirror", action="store_true", help="show the unmirrored camera image")
    parser.add_argument(
        "--handedness",
        choices=("right", "left"),
        default=None,
        help="playing-hand configuration (default: saved preference or right)",
    )
    parser.add_argument("--list-cameras", action="store_true", help="list camera indices that deliver a frame and exit")
    parser.add_argument("--legacy", action="store_true", help="run the original generic hand/body tracking utility")
    # Legacy tracker options stay available behind --legacy.
    parser.add_argument("--no-face", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--record", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--export", action="store_true", help=argparse.SUPPRESS)
    return parser


def _default_outdir(explicit: str | None) -> str:
    if explicit is not None:
        return explicit
    if getattr(sys, "frozen", False):
        from .storage import user_data_dir

        return str(user_data_dir() / "recordings")
    return "recordings"


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    outdir = _default_outdir(args.outdir)
    try:
        from .capture import CameraError, list_cameras
    except (ImportError, OSError) as exc:
        _report_startup_error("OpenCV unavailable", f"The camera runtime could not load: {exc}")
        return 2

    if args.list_cameras:
        try:
            found = list_cameras()
        except Exception as exc:
            _report_startup_error("Camera check failed", str(exc))
            return 2
        if found:
            print("Available camera indices:", ", ".join(map(str, found)))
        else:
            print("No cameras found.")
        return 0

    if args.legacy:
        try:
            from .app import App
            from .settings import Settings

            settings = Settings(
                show_face=not args.no_face,
                mirror=not args.no_mirror,
                record_video=args.record,
                export_data=args.export,
                width=args.width,
                height=args.height,
                camera_index=args.camera,
            )
            App(settings, outdir=outdir).run()
        except SystemExit as exc:
            return 0 if exc.code in (None, 0) else 1
        except Exception as exc:
            _report_startup_error("Could not start the legacy tracker", str(exc))
            return 2
        return 0

    try:
        from .settings import StudioSettings
        from .studio import StudioApp

        settings = StudioSettings.load()
        if args.camera is not None:
            settings.camera_index = args.camera
        if args.width is not None:
            settings.width = args.width
        if args.height is not None:
            settings.height = args.height
        if args.no_mirror:
            settings.mirror = False
        if args.handedness is not None:
            settings.handedness = args.handedness
        StudioApp(settings=settings, outdir=outdir).run()
    except CameraError as exc:
        _report_startup_error("Camera unavailable", str(exc))
        return 2
    except FileNotFoundError as exc:
        _report_startup_error("Required model or asset is missing", str(exc))
        return 2
    except Exception as exc:
        _report_startup_error("Could not start Air Violin Studio", str(exc))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
