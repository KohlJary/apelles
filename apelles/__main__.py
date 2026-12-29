"""apelles look IMG | apelles ask IMG WORDS | apelles paint CALLS.json OUTDIR | apelles replay LOG OUTDIR"""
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
    from .ask import __doc__ as ask_doc
    ak = sub.add_parser("ask", help="a closer look at one thing, asked for in words", description=ask_doc,
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    ak.add_argument("image"); ak.add_argument("words", nargs="*", help="what to look at, `;` between them (default: stdin)")
    ak.add_argument("--since", help="an earlier image: keeps shape letters stable")
    ak.add_argument("--names", help="a JSON file that remembers names given with `call e the crown`")
    ak.add_argument("--cols", type=int, default=32); ak.add_argument("--rows", type=int, default=24)
    pt = sub.add_parser("paint", help="paint a JSON list of calls")
    pt.add_argument("calls"); pt.add_argument("outdir")
    pt.add_argument("--size", default="512x384"); pt.add_argument("--ground", default="#ffffff")
    pt.add_argument("--grid", type=int, default=4); pt.add_argument("--painter", default="unknown"); pt.add_argument("--title", default="")
    dr = sub.add_parser("drill", help="drills with an answer key: new, run")
    dsub = dr.add_subparsers(dest="dcmd", required=True)
    dn = dsub.add_parser("new", help="set up a value-scale drill: drill.json, BRIEF.md, start/")
    dn.add_argument("outdir"); dn.add_argument("--mode", default="grays", choices=["grays", "hues", "equal"])
    dn.add_argument("--seed", type=int, default=1)
    drn = dsub.add_parser("run", help="check, paint and score the painter's calls")
    drn.add_argument("drill"); drn.add_argument("calls"); drn.add_argument("outdir")
    drn.add_argument("--painter", default="unknown")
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
    elif a.cmd == "ask":
        from . import cortex
        from .ask import answer
        prev = cortex.perceive(a.since, a.cols, a.rows, fold=True) if a.since else None
        text, bad = answer(a.image, " ".join(a.words) or sys.stdin.read(), a.cols, a.rows, prev, a.names)
        print(text)
        return 1 if bad else 0
    elif a.cmd == "paint":
        w, h = (int(n) for n in a.size.lower().split("x"))
        out = session.paint(json.load(open(a.calls)), a.outdir, size=(w, h), ground=a.ground,
                            grid=a.grid, painter=a.painter, title=a.title)
        print(out)
    elif a.cmd == "drill":
        from . import drill
        from pathlib import Path
        if a.dcmd == "new":
            d = drill.new(a.mode, a.seed)
            o = Path(a.outdir); o.mkdir(parents=True, exist_ok=True)
            (o / "drill.json").write_text(json.dumps(d, indent=1) + "\n")
            (o / "BRIEF.md").write_text(drill.brief(d))
            session.paint(drill.setup_calls(d), o / "start", size=tuple(d["size"]), ground=d["ground"],
                          painter="drill", title="value scale start")
            print(o / "BRIEF.md")
        else:
            sc = drill.run(json.load(open(a.drill)), json.load(open(a.calls)), a.outdir, painter=a.painter)
            print(drill.render_score(sc))
    else:
        r = session.replay(a.log, a.outdir)
        print(json.dumps(r, indent=1))
        return 0 if r["identical"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
