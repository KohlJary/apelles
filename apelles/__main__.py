"""apelles look IMG | apelles paint CALLS.json OUTDIR | apelles replay LOG OUTDIR"""
import argparse, json, sys
from .read import describe, render_text, render_map
from . import session


def main(argv=None):
    ap = argparse.ArgumentParser(prog="apelles", description="Hands in GIMP, eyes with no model, a why for every stroke.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lk = sub.add_parser("look", help="the structured read of a canvas")
    lk.add_argument("image"); lk.add_argument("--grid", type=int, default=4); lk.add_argument("--json", action="store_true")
    lk.add_argument("--regions", action="store_true", help="the old 4x4 region table")
    lk.add_argument("--since", help="an earlier image: adds @changes and keeps shape letters stable")
    lk.add_argument("--expand", help="drill into one shape by its letter")
    lk.add_argument("--cols", type=int, default=32); lk.add_argument("--rows", type=int, default=24)
    lk.add_argument("--channels", default="value,hue,edge,scene")
    pt = sub.add_parser("paint", help="paint a JSON list of calls")
    pt.add_argument("calls"); pt.add_argument("outdir")
    pt.add_argument("--size", default="512x384"); pt.add_argument("--ground", default="#ffffff")
    pt.add_argument("--grid", type=int, default=4); pt.add_argument("--painter", default="unknown"); pt.add_argument("--title", default="")
    rp = sub.add_parser("replay", help="re-run a log and check it gives the same pixels")
    rp.add_argument("log"); rp.add_argument("outdir")
    a = ap.parse_args(argv)
    if a.cmd == "look":
        d = describe(a.image, a.grid)
        if a.json or a.regions:
            print(json.dumps(d, indent=1) if a.json else render_text(d))
        else:
            from . import cortex
            prev = cortex.perceive(a.since, a.cols, a.rows, fold=True) if a.since else None
            rd = cortex.perceive(a.image, a.cols, a.rows, previous=prev, fold=True)
            print(cortex.expand(a.image, a.expand, rd) if a.expand else
                  cortex.render(rd, tuple(a.channels.split(",")), previous=prev))
    elif a.cmd == "paint":
        w, h = (int(n) for n in a.size.lower().split("x"))
        out = session.paint(json.load(open(a.calls)), a.outdir, size=(w, h), ground=a.ground,
                            grid=a.grid, painter=a.painter, title=a.title)
        print(out)
    else:
        r = session.replay(a.log, a.outdir)
        print(json.dumps(r, indent=1))
        return 0 if r["identical"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
