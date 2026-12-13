"""Launch the studio or verify synthesis without GUI, camera or audio I/O."""

import argparse
from pathlib import Path
import sys

from . import __version__


def main(argv=None):
    parser = argparse.ArgumentParser(prog="air-violin-studio", description="Local webcam violin and practice studio")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--demo", action="store_true", help="replace the camera with labeled, simulated gestures")
    parser.add_argument("--silent", action="store_true", help="do not open a sound device")
    parser.add_argument("--list-cameras", action="store_true", help="probe camera indices 0 through 5, then exit")
    parser.add_argument("--render-wav", metavar="PATH", help="render a two-second built-in example offline, then exit")
    parser.add_argument("--smoke-test", action="store_true", help="run the simulated GUI briefly and exit")
    parser.add_argument("--screenshots", type=Path, help="save six real demo UI screenshots (implies smoke test)")
    args = parser.parse_args(argv)
    if args.render_wav:
        from .audio import offline_wav

        try:
            offline_wav(args.render_wav)
        except OSError as exc:
            print(f"Could not write WAV: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.list_cameras:
        from hand_tracker.capture import list_cameras

        found = list_cameras()
        print("Working camera indices: " + (", ".join(map(str, found)) if found else "none"))
        return 0 if found else 1
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .store import Store
    from .ui import Studio

    app = QApplication([sys.argv[0]])
    app.setApplicationName("Air Violin Studio")
    if args.smoke_test or args.screenshots:
        from tempfile import TemporaryDirectory

        temporary = TemporaryDirectory()
        store = Store(temporary.name)
        window = Studio(demo=True, silent=True, store=store)
        names = ("home", "performance", "practice", "calibration", "settings", "summary")

        def advance(index):
            if index == len(names):
                window.close()
                app.exit(0)
                return
            window.navigate(index)
            if index == 1:
                window.start_session(window.options[0])

            def snapshot():
                if args.screenshots:
                    try:
                        args.screenshots.mkdir(parents=True, exist_ok=True)
                        if not window.grab().save(str(args.screenshots / (names[index] + ".png"))):
                            raise OSError("Qt could not save this screenshot")
                    except OSError as exc:
                        print(f"Screenshot failed: {exc}", file=sys.stderr)
                        app.exit(1)
                        return
                advance(index + 1)

            QTimer.singleShot(1150 if index == 1 else 130, snapshot)

        window.show()
        QTimer.singleShot(100, lambda: advance(0))
        try:
            return app.exec()
        finally:
            temporary.cleanup()
    window = Studio(demo=args.demo, silent=args.silent)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
